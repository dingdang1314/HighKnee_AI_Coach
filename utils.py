import cv2
import os
import time
from datetime import datetime
import numpy as np
from PIL import Image, ImageDraw, ImageFont


# 导入数据库管理器
try:
    from database_manager import DatabaseManager
except ImportError:
    print("警告: 无法导入DatabaseManager，数据库功能将不可用")
    DatabaseManager = None


class VoiceAssistant:
    def __init__(self):
        self.last_speak_times = {}
        self.cooldown_limit = 3.0
        self.engine = None
        try:
            import win32com.client
            self.engine = win32com.client.Dispatch("SAPI.SpVoice")
        except:
            pass

    def speak(self, text):
        if not text: return
        txt_str = str(text)
        is_countdown = txt_str.isdigit() or txt_str in ["开始", "训练结束"]

        if not is_countdown and txt_str != "准备开始":
            curr_time = time.time()
            if curr_time - self.last_speak_times.get(txt_str, 0) < self.cooldown_limit:
                return
            self.last_speak_times[txt_str] = curr_time

        if self.engine:
            try:
                # 全部改为异步 (flags=1 或 3)，不卡主程序画面
                flags = 3 if is_countdown else 1
                self.engine.Speak(txt_str, flags)
            except:
                pass

    def is_speaking(self):
        """检查是否正在说话"""
        if self.engine:
            # 2 = 正在说话, 0/1 = 停止或等待[cite: 8]
            return self.engine.Status.RunningState == 2
        return False

def put_chinese_text(img, text, position, text_color=(0, 255, 0), font_size=30):
    """在图像上添加中文文字"""
    try:
        img_pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)
        font = ImageFont.truetype("simhei.ttf", font_size)
        draw.text(position, text, font=font, fill=text_color)
        return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
    except:
        return img

class VideoManager:
    def __init__(self, fps=30, width=1200, height=600, db_manager=None):
        self.temp_path = "temp_record.avi"
        self.fourcc = cv2.VideoWriter_fourcc(*'XVID')
        self.writer = None
        self.width, self.height, self.fps = width, height, fps

        # 使用传入的数据库管理器（不再自己创建）
        self.db_manager = db_manager
        self.current_video_id = None
        self.user_id = None  # 新增：当前用户ID

    def write_frame(self, frame, frame_idx, frame_data=None):
        """写入帧并存储得分到数据库"""
        if self.writer is None:
            self.writer = cv2.VideoWriter(self.temp_path, self.fourcc, self.fps, (self.width, self.height))
        self.writer.write(cv2.resize(frame, (self.width, self.height)))

        # 移除异步存储，避免多线程数据库连接冲突
        # 帧数据将在训练结束后批量存储到数据库
        pass

    def start_new_video(self, video_type='训练'):
        """开始新的视频录制"""
        if not self.db_manager:
            print("数据库未连接，无法生成视频ID")
            return None

        # 命名规则：用户ID_年月日_时分秒 (如: 001_20260510_153022)
        time_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.current_video_id = f"{self.user_id}_{time_str}"

        # 插入视频记录（传入用户ID）
        self.db_manager.insert_video(
            self.current_video_id,
            f"{self.current_video_id}_{video_type}.avi",
            video_type,
            user_id=self.user_id
        )

        return self.current_video_id

    def save_original_video(self, save_path, duration=None, frame_count=None):
        """保存原始视频"""
        if self.writer:
            self.writer.release()
            self.writer = None

        if not os.path.exists(self.temp_path):
            return False

        # 复制临时文件到目标路径
        import shutil
        shutil.copy2(self.temp_path, save_path)

        # 更新视频记录
        if self.db_manager and self.current_video_id and duration and frame_count:
            try:
                cursor = self.db_manager.connection.cursor()
                query = "UPDATE videos SET duration = %s, frame_count = %s WHERE id = %s"
                cursor.execute(query, (duration, frame_count, self.current_video_id))
                self.db_manager.connection.commit()
                cursor.close()
            except Exception as e:
                print(f"更新视频记录时出错: {e}")

        return True

    def generate_summary(self, save_path, video_id, best_idx, worst_idx):
        """生成复盘视频 - 3秒多片段无缝拼接版"""
        if self.writer:
            self.writer.release()
            self.writer = None

        if not os.path.exists(self.temp_path):
            return "录制失败"

        if self.db_manager:
            frame_records = self.db_manager.get_frame_scores(video_id)
        else:
            return "数据库未连接，无法获取帧得分"

        cap = cv2.VideoCapture(self.temp_path)
        if not cap.isOpened():
            return "无法打开临时视频文件"

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = self.fps
        out = cv2.VideoWriter(save_path, self.fourcc, fps, (self.width, self.height))

        #只提取带有真理标签的真实动作帧
        action_peaks = []
        for f_idx, data in frame_records.items():
            if data.get('is_action_peak', False):
                action_peaks.append({
                    'frame': f_idx,
                    'score': data.get('score', 0),
                    'feedback': data.get('feedback', '')
                })

        if not action_peaks:
            cap.release()
            out.release()
            return "未检测到有效动作，无法生成复盘"

        #提取 1段优秀片段 (3秒)
        best_clips = []
        peaks_desc = sorted(action_peaks, key=lambda x: x['score'], reverse=True)
        if peaks_desc:
            top_peak = peaks_desc[0]
            start_f = max(0, top_peak['frame'] - int(fps * 0.5))  # 往前推半秒看到起势
            best_clips.append({
                "start": start_f,
                "end": min(total_frames, start_f + int(fps * 3)),
                "score": top_peak['score'],
                "feedback": ""
            })

        # 提取最多 3段待改进片段 (每段3秒，自动防重叠拼接)
        worst_clips = []
        peaks_asc = sorted(action_peaks, key=lambda x: x['score'])
        used_ranges = [(best_clips[0]['start'], best_clips[0]['end'])] if best_clips else []

        for peak in peaks_asc:
            if len(worst_clips) >= 3:
                break

            start_f = max(0, peak['frame'] - int(fps * 0.5))
            end_f = min(total_frames, start_f + int(fps * 3))

            # 防重叠查重
            overlap = False
            for r in used_ranges:
                if not (end_f < r[0] or start_f > r[1]):
                    overlap = True
                    break

            if not overlap:
                worst_clips.append({
                    "start": start_f,
                    "end": end_f,
                    "score": peak['score'],
                    "feedback": peak['feedback']
                })
                used_ranges.append((start_f, end_f))

        # 渲染写入视频
        def write_clips(clips_to_write, title, color, is_slow_mo=False):
            clips_to_write.sort(key=lambda x: x["start"])  # 确保时间轴前进
            frames_written = 0
            for clip in clips_to_write:
                cap.set(cv2.CAP_PROP_POS_FRAMES, clip['start'])
                for f in range(clip['start'], clip['end']):
                    ret, frame = cap.read()
                    if not ret: break

                    # 打上文字水印
                    frame = put_chinese_text(frame, title, (10, 30), color, 30)
                    frame = put_chinese_text(frame, f"得分: {clip['score']}", (10, 70), color, 25)
                    if title == "动作需要改进" and clip['feedback']:
                        frame = put_chinese_text(frame, f"原因: {clip['feedback']}", (10, 110), color, 25)

                    out.write(frame)
                    frames_written += 1
                    if is_slow_mo:
                        out.write(frame)  # 慢放写两次
                        frames_written += 1
            return frames_written

        # 写入视频流
        best_written = write_clips(best_clips, "优秀训练片段", (0, 255, 0), is_slow_mo=False)
        worst_written = write_clips(worst_clips, "动作需要改进", (0, 0, 255), is_slow_mo=True)

        cap.release()
        out.release()

        total_sec = (best_written + worst_written) / fps
        return f"复盘已生成！"

    def clear_temp_file(self):
        """清除临时文件"""
        if self.writer:
            self.writer.release()
            self.writer = None
        if os.path.exists(self.temp_path):
            os.remove(self.temp_path)

    def close(self):
        """关闭数据库连接"""
        if self.db_manager:
            self.db_manager.close()
