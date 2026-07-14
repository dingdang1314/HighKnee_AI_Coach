import numpy as np
import time


class HighKneeProcessor:
    """
    高抬腿动作处理器 - 终极纯净数学闭环版
    1. 完美补齐初始化变量，修复崩溃 Bug。
    2. 遵循加法模型：纯站立仅评估躯干(5~30分)；动作结算(20~100分)。绝不强制写 0！
    3. 数据真理标签：动作峰值帧打上 is_action_peak=True 供剪辑引擎抓取，完美隔离脏数据。
    4. 膝盖高度锁：强制判定双膝高度差，彻底杜绝“弯腰导致的假性抬腿”。
    5. 全量扣分曝光：在复盘和提示中展示所有拉胯原因。
    """

    def __init__(self):
        self.counter = 0
        self.stage = "down"

        self.valid_intervals = []
        self.cv_value = 0.0

        self.rep_max_thigh = 0
        self.rep_max_trunk = 0
        self.rep_peak_frame_idx = 0
        self.rep_trunk_angles = []

        self.rep_scores_history = []
        self.cv_scores_history = []

        self.last_rep_score = 0
        self.last_rep_feedback = "站姿良好，准备开始"
        self.last_rep_time = 0
        self.last_rhythm_warning_time = 0

        self.current_metrics = {
            "thigh_angle": 0, "knee_angle": 0, "trunk_angle": 0,
            "score": 0, "cv_value": 0.0
        }

        self.frame_records = {}
        self.best_frame_idx = 0
        self.worst_frame_idx = 0
        self.min_score = 101
        self.max_score = -1
        self.is_active = False

    def get_3d_vertical_deviation(self, upper_point, lower_point):
        """计算 3D 空间偏离绝对垂直线的角度"""
        dx = lower_point[0] - upper_point[0]
        dy = lower_point[1] - upper_point[1]
        dz = lower_point[2] - upper_point[2]
        magnitude = np.sqrt(dx ** 2 + dy ** 2 + dz ** 2)
        if magnitude == 0: return 0.0

        # 移除 abs(dy)，允许角度超过 90 度，解决大腿抬太高被折叠的 Bug
        cos_theta = dy / magnitude
        return np.degrees(np.arccos(np.clip(cos_theta, -1.0, 1.0)))

    def calculate_3d_angle(self, a, b, c):
        """计算 3D 空间三点夹角"""
        try:
            a, b, c = np.array(a), np.array(b), np.array(c)
            ba = a - b
            bc = c - b
            cosine_angle = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-6)
            return np.degrees(np.arccos(np.clip(cosine_angle, -1.0, 1.0)))
        except:
            return 0.0

    def calculate_2d_angle(self, a, b, c):
        """计算 2D 投影平面夹角，彻底剔除 MediaPipe Z 轴乱飘的影响"""
        try:
            # 乘以 1.333 是为了校正 640x480 (4:3) 的画面比例，防止角度挤压
            a = np.array([a[0] * 1.333, a[1]])
            b = np.array([b[0] * 1.333, b[1]])
            c = np.array([c[0] * 1.333, c[1]])
            ba = a - b
            bc = c - b
            cosine_angle = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-6)
            return np.degrees(np.arccos(np.clip(cosine_angle, -1.0, 1.0)))
        except:
            return 0.0

    def is_landmark_valid(self, landmark):
        if landmark is None: return False
        return (0 <= landmark.x <= 1 and 0 <= landmark.y <= 1) and not np.isnan(landmark.x)

    def process_frame(self, landmarks, mp_pose, frame_idx):
        try:
            if not self.is_active:
                return self.counter, self.current_metrics, "", ""

            now = time.time()

            # ------------------------------------------
            #身体特征点与 3D 角度计算
            # ------------------------------------------
            l_shoulder = landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value]
            r_shoulder = landmarks[mp_pose.PoseLandmark.RIGHT_SHOULDER.value]
            l_hip = landmarks[mp_pose.PoseLandmark.LEFT_HIP.value]
            r_hip = landmarks[mp_pose.PoseLandmark.RIGHT_HIP.value]
            l_knee = landmarks[mp_pose.PoseLandmark.LEFT_KNEE.value]
            r_knee = landmarks[mp_pose.PoseLandmark.RIGHT_KNEE.value]
            l_ankle = landmarks[mp_pose.PoseLandmark.LEFT_ANKLE.value]
            r_ankle = landmarks[mp_pose.PoseLandmark.RIGHT_ANKLE.value]

            if not all(self.is_landmark_valid(lm) for lm in [l_shoulder, r_shoulder, l_hip, r_hip, l_knee, r_knee]):
                return self.counter, self.current_metrics, "", ""

            if l_knee.y < r_knee.y:
                raised_hip, raised_knee = l_hip, l_knee
                standing_hip, standing_knee, standing_ankle = r_hip, r_knee, r_ankle
            else:
                raised_hip, raised_knee = r_hip, r_knee
                standing_hip, standing_knee, standing_ankle = l_hip, l_knee, l_ankle

            mid_shoulder_x, mid_shoulder_y, mid_shoulder_z = (l_shoulder.x + r_shoulder.x) / 2, (
                        l_shoulder.y + r_shoulder.y) / 2, (l_shoulder.z + r_shoulder.z) / 2
            mid_hip_x, mid_hip_y, mid_hip_z = (l_hip.x + r_hip.x) / 2, (l_hip.y + r_hip.y) / 2, (l_hip.z + r_hip.z) / 2

            raised_thigh_angle = self.get_3d_vertical_deviation(
                [raised_hip.x, raised_hip.y, raised_hip.z], [raised_knee.x, raised_knee.y, raised_knee.z])
            trunk_angle = self.get_3d_vertical_deviation(
                [mid_shoulder_x, mid_shoulder_y, mid_shoulder_z], [mid_hip_x, mid_hip_y, mid_hip_z])
            # 剔除 Z 轴，仅使用 X 和 Y 计算真实的视觉弯曲度
            standing_knee_angle = self.calculate_2d_angle(
                [standing_hip.x, standing_hip.y],
                [standing_knee.x, standing_knee.y],
                [standing_ankle.x, standing_ankle.y]
            )

            out_warning = ""
            if trunk_angle > 25:
                out_warning = "身体前倾，请挺直腰背！"

            # ------------------------------------------
            # 实时站立评估 (最低5分，最高30分)
            # ------------------------------------------
            if trunk_angle <= 15:
                realtime_trunk_score = 30
            elif trunk_angle <= 25:
                realtime_trunk_score = 15
            else:
                realtime_trunk_score = 5

            # 计算双膝高度差 (MediaPipe中Y坐标越小位置越高)
            knee_y_diff = standing_knee.y - raised_knee.y

            just_finished_rep = False

            # ------------------------------------------
            # 3. 动作状态机
            # ------------------------------------------
            # 大腿倾斜 > 35度 且 抬起腿确实比支撑腿高
            if raised_thigh_angle > 35 and knee_y_diff > 0.05:
                if self.stage == "down":
                    self.stage = "up"
                    self.rep_max_thigh = raised_thigh_angle
                    self.rep_max_trunk = trunk_angle
                    self.rep_peak_frame_idx = frame_idx
                    self.rep_trunk_angles = [trunk_angle]
                else:
                    if raised_thigh_angle > self.rep_max_thigh:
                        self.rep_max_thigh = raised_thigh_angle
                        self.rep_peak_frame_idx = frame_idx
                    if trunk_angle > self.rep_max_trunk:
                        self.rep_max_trunk = trunk_angle
                    self.rep_trunk_angles.append(trunk_angle)

            # 动作结束，脚落下，开始自然结算
            if raised_thigh_angle < 25 and self.stage == "up":
                self.stage = "down"
                just_finished_rep = True
                self.counter += 1

                # 节奏断点重置
                if self.last_rep_time > 0 and (now - self.last_rep_time < 3.0):
                    self.valid_intervals.append(now - self.last_rep_time)
                else:
                    self.valid_intervals = []

                rep_quality_score = 0
                feedback_tags = []

                # --- 自然评估逻辑 (极度拉胯也有底线分) ---

                #抬腿 (满分30)
                if self.rep_max_thigh >= 70:
                    rep_quality_score += 30
                elif self.rep_max_thigh >= 50:
                    rep_quality_score += 15
                    feedback_tags.append("抬腿高度可加强")
                else:
                    rep_quality_score += 5
                    feedback_tags.append("抬腿幅度严重不足")

                #躯干 (满分30)
                avg_trunk = np.mean(self.rep_trunk_angles) if self.rep_trunk_angles else trunk_angle
                if avg_trunk <= 15:
                    rep_quality_score += 30
                elif avg_trunk <= 25:
                    rep_quality_score += 15
                    feedback_tags.append("动作中有轻微弯腰")
                else:
                    rep_quality_score += 5
                    feedback_tags.append("动作严重前倾")

                #缓冲 (满分20) - 阈值为 178 度
                if standing_knee_angle < 178:
                    rep_quality_score += 20
                else:
                    rep_quality_score += 5
                    feedback_tags.append("支撑腿需微曲缓冲")

                self.rep_scores_history.append(rep_quality_score)

                #节奏 (满分20)
                current_cv_score = 20
                if len(self.valid_intervals) > 1:
                    recent_intervals = self.valid_intervals[-10:]
                    self.cv_value = np.std(recent_intervals) / np.mean(recent_intervals) if np.mean(
                        recent_intervals) != 0 else 0

                    if self.cv_value < 0.25:
                        current_cv_score = 20
                    elif self.cv_value < 0.4:
                        current_cv_score = 10
                        if now - self.last_rhythm_warning_time > 5.0:
                            out_warning = "整体节奏可更稳定"
                            feedback_tags.append("整体节奏可更稳定")
                            self.last_rhythm_warning_time = now
                    else:
                        current_cv_score = 5
                        if now - self.last_rhythm_warning_time > 5.0:
                            out_warning = "动作节奏不稳，请匀速"
                            feedback_tags.append("动作节奏不稳")
                            self.last_rhythm_warning_time = now
                else:
                    self.cv_value = 0.0

                self.cv_scores_history.append(current_cv_score)

                # --- 融合总分 (区间: 20 ~ 100) ---
                final_rep_score = rep_quality_score + current_cv_score
                self.last_rep_score = final_rep_score

                if not feedback_tags:
                    self.last_rep_feedback = "完美！"
                else:
                    # 展示扣分项目
                    self.last_rep_feedback = " + ".join(feedback_tags)

                self.last_rep_time = now

                # 核心真理绑定：仅在此帧确认为动作最高点！
                self.frame_records[self.rep_peak_frame_idx] = {
                    "score": final_rep_score,
                    "feedback": self.last_rep_feedback,
                    "thigh_angle": self.rep_max_thigh,
                    "knee_angle": standing_knee_angle,
                    "trunk_angle": self.rep_max_trunk,
                    "cv_value": self.cv_value,
                    "is_action_peak": True  # <--- 真理标签
                }

                if final_rep_score > self.max_score:
                    self.max_score = final_rep_score
                    self.best_frame_idx = self.rep_peak_frame_idx
                if self.worst_frame_idx == 0 or final_rep_score < self.min_score:
                    self.min_score = final_rep_score
                    self.worst_frame_idx = self.rep_peak_frame_idx

                # 重置
                self.rep_max_thigh = 0
                self.rep_max_trunk = 0
                self.rep_trunk_angles = []

            # ------------------------------------------
            # 仪表盘渲染分配
            # ------------------------------------------
            out_feedback = ""
            if not out_warning and self.counter > 0 and (now - self.last_rep_time < 2.0):
                if self.last_rep_feedback != "完美！":
                    out_feedback = self.last_rep_feedback

            # 动作结算分数展示留存 2.5 秒，超时自动切回站立表现分数
            if self.counter > 0 and (now - self.last_rep_time < 2.5):
                display_score = self.last_rep_score
            else:
                display_score = realtime_trunk_score

            self.current_metrics = {
                "thigh_angle": raised_thigh_angle,
                "knee_angle": standing_knee_angle,
                "trunk_angle": trunk_angle,
                "score": display_score,
                "cv_value": self.cv_value
            }

            # ------------------------------------------
            # 帧记录写入 (处理非峰值帧)
            # ------------------------------------------
            # 记录真实的 display_score (30, 15, 5 或 刚刚沉淀的过渡分)
            # 绝不强写0，但打上 False 标签让复盘引擎忽略
            if frame_idx != self.rep_peak_frame_idx or not just_finished_rep:
                db_feedback = out_warning if out_warning else (out_feedback if out_feedback else "动作标准")
                self.frame_records[frame_idx] = {
                    "score": display_score,
                    "feedback": db_feedback,
                    "thigh_angle": raised_thigh_angle,
                    "knee_angle": standing_knee_angle,
                    "trunk_angle": trunk_angle,
                    "cv_value": self.cv_value,
                    "is_action_peak": False  # <--- 假标签 (非动作峰值)
                }

            return self.counter, self.current_metrics, out_feedback, out_warning

        except Exception as e:
            print(f"Processor Error: {e}")
            return self.counter, self.current_metrics, "", ""

    def get_final_session_score(self):
        """获取训练结束后的整体究极总评"""
        if not self.rep_scores_history: return 0
        avg_action_quality = np.mean(self.rep_scores_history)
        avg_cv_rhythm = np.mean(self.cv_scores_history) if self.cv_scores_history else 20
        return round(avg_action_quality + avg_cv_rhythm, 1)

    def reset(self):
        self.counter = 0
        self.stage = "down"
        self.valid_intervals = []
        self.cv_value = 0.0
        self.rep_max_thigh = 0
        self.rep_max_trunk = 0
        self.rep_trunk_angles = []
        self.rep_scores_history = []
        self.cv_scores_history = []
        self.last_rep_score = 0
        self.last_rep_feedback = "站姿良好，准备开始"
        self.last_rep_time = 0
        self.last_rhythm_warning_time = 0
        self.frame_records = {}
        self.max_score = -1
        self.min_score = 101
        self.is_active = False