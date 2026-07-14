import sys
import os
import cv2
import numpy as np
import time

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QVBoxLayout,
    QHBoxLayout, QPushButton, QComboBox, QFileDialog, QFrame, QCheckBox,
    QStackedWidget, QListWidget, QListWidgetItem, QScrollArea, QSizePolicy, QLineEdit, QGridLayout
)

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QRectF
from PySide6.QtGui import QImage, QPixmap, QFont, QPainter, QColor, QPen, QIcon, QPainterPath

# 导入数据库管理模块
from database_manager import DatabaseManager

# MediaPipe Tasks API 导入
from mediapipe.tasks.python.vision import (
    PoseLandmarker, PoseLandmarkerOptions, PoseLandmark, PoseLandmarksConnections
)
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision.core.vision_task_running_mode import VisionTaskRunningMode
import mediapipe as mp

# PoseLandmark 枚举（兼容旧代码的 mp_pose.PoseLandmark 调用）
mp_pose = type('mp_pose', (), {'PoseLandmark': PoseLandmark})()
mp_drawing = None  # 旧 drawing_utils 不存在于 Tasks API，使用自定义绘制

# 自定义骨骼绘制函数
def _draw_landmarks(image, landmarks, width, height):
    """替代 mp.solutions.drawing_utils.draw_landmarks 的绘制函数"""
    connections = PoseLandmarksConnections.POSE_LANDMARKS
    # 绘制连接线
    for conn in connections:
        start_lm = landmarks[conn.start]
        end_lm = landmarks[conn.end]
        if start_lm.visibility > 0.5 and end_lm.visibility > 0.5:
            x1, y1 = int(start_lm.x * width), int(start_lm.y * height)
            x2, y2 = int(end_lm.x * width), int(end_lm.y * height)
            cv2.line(image, (x1, y1), (x2, y2), (0, 255, 0), 2)
    # 绘制关键点
    for lm in landmarks:
        if lm.visibility > 0.5:
            cx, cy = int(lm.x * width), int(lm.y * height)
            cv2.circle(image, (cx, cy), 4, (0, 0, 255), -1)

# 导入自定义模块
try:
    from processor import HighKneeProcessor
    from utils import VoiceAssistant, VideoManager
    from image_preprocessor import ImagePreprocessor
    from login_window import LoginWindow, CustomMessageBox
    from profile_page import ProfilePage
    from admin_page import AdminPage
except ImportError as e:
    print(f"核心模块导入失败: {e}")


class RoundedAvatarLabel(QLabel):
    """圆形头像组件"""
    def __init__(self, size=50, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._pixmap = None

    def setPixmap(self, pixmap):
        self._pixmap = pixmap
        super().setPixmap(pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        ))
        self.update()

    def paintEvent(self, event):
        if self._pixmap:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)

            # 创建圆形裁剪区域
            path = QPainterPath()
            path.addEllipse(QRectF(self.rect()))
            painter.setClipPath(path)

            # 绘制缩放后的图片
            scaled = self._pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)


class VideoThread(QThread):
    change_pixmap_signal = Signal(np.ndarray)
    update_data_signal = Signal(int, dict, str, str)
    voice_signal = Signal(str)

    def __init__(self, cam_index, user_id=None):
        super().__init__()
        self.cam_index = int(cam_index)
        self._run_flag = True
        self.is_recording = False
        self.processor = HighKneeProcessor()
        self.video_manager = VideoManager()
        self.preprocessor = ImagePreprocessor(enable_preprocessing=False)
        self.user_id = user_id
        self.show_enhanced = False

    def run(self):
        cap = cv2.VideoCapture(self.cam_index, cv2.CAP_DSHOW)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        # 创建 PoseLandmarker（使用VIDEO模式支持帧间跟踪）
        import os as _os
        _model_dir = _os.path.dirname(_os.path.abspath(__file__))
        _model_path = _os.path.join(_model_dir, 'pose_landmarker_lite.task')
        base_options = BaseOptions(model_asset_path=_model_path)
        options = PoseLandmarkerOptions(
            base_options=base_options,
            running_mode=VisionTaskRunningMode.VIDEO,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        landmarker = PoseLandmarker.create_from_options(options)

        # 预热模型，避免首帧检测耗时过长导致UI卡顿
        try:
            _dummy = np.zeros((480, 640, 3), dtype=np.uint8)
            _dummy_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=_dummy)
            landmarker.detect_for_video(_dummy_img, 0)
            del _dummy_img, _dummy
        except:
            pass

        recorded_frame_idx = 0  #录制视频的专属帧号
        h, w = 640, 480
        _start_time = time.time()

        while self._run_flag:
            ret, frame = cap.read()
            if not ret: break
            frame = cv2.flip(frame, 1)
            h, w = frame.shape[:2]

            #图像增强预处理
            processed_frame = self.preprocessor.process(frame)
            # 确保数据连续，防止MediaPipe崩溃
            rgb_img = np.ascontiguousarray(
                cv2.cvtColor(processed_frame, cv2.COLOR_BGR2RGB))
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_img)

            try:
                _ts_ms = int((time.time() - _start_time) * 1000)
                results = landmarker.detect_for_video(mp_image, _ts_ms)
            except Exception as _e:
                print(f'MediaPipe检测异常: {_e}')
                del mp_image
                continue
            del mp_image

            #提取 landmarks（新 API 返回列表，每项对应一个人）
            pose_landmarks = results.pose_landmarks[0] if results.pose_landmarks else None

            #绘制骨骼线
            if pose_landmarks:
                _draw_landmarks(frame, pose_landmarks, w, h)
                if frame is not processed_frame:
                    _draw_landmarks(processed_frame, pose_landmarks, w, h)

            #录制与算分逻辑
            if self.is_recording:
                try:
                    frame_data = {
                        'score': 0, 'feedback': '', 'thigh_angle': 0,
                        'knee_angle': 0, 'trunk_angle': 0, 'cv_value': 0.0
                    }

                    if pose_landmarks:
                        count, metrics, feedback, warning = self.processor.process_frame(
                            pose_landmarks, mp_pose, recorded_frame_idx)

                        frame_data = {
                            'score': metrics.get('score', 0),
                            'feedback': feedback,
                            'thigh_angle': metrics.get('thigh_angle', 0),
                            'knee_angle': metrics.get('knee_angle', 0),
                            'trunk_angle': metrics.get('trunk_angle', 0),
                            'cv_value': metrics.get('cv_value', 0.0),
                            'is_action_peak': self.processor.frame_records.get(recorded_frame_idx, {}).get(
                                'is_action_peak', False)
                        }

                        self.update_data_signal.emit(count, metrics, feedback, warning)

                        if feedback: self.voice_signal.emit(feedback)
                        if warning: self.voice_signal.emit(warning)

                    # 录制始终保存【原图 frame】，保证你生成的复盘视频色彩自然，不辣眼睛
                    self.video_manager.write_frame(frame, recorded_frame_idx, frame_data)
                    recorded_frame_idx += 1

                except Exception as e:
                    print(f"计算逻辑错误: {e}")

            #  核心渲染分发：根据 UI 面板的开关，决定把哪张图发给屏幕显示
            # 使用 getattr 防错，防止线程刚启动时 self.show_enhanced 还没初始化
            show_enhanced_screen = getattr(self, 'show_enhanced', False)
            display_frame = processed_frame if show_enhanced_screen else frame

            self.change_pixmap_signal.emit(display_frame)

        landmarker.close()
        cap.release()

    def stop(self):
        self._run_flag = False
        # 最多等待2秒，避免卡死UI
        if not self.wait(2000):
            print("[DEBUG] 线程未在2秒内结束，强制终止")
            self.terminate()
            self.wait()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("多动")
        self.setWindowIcon(QIcon("app_icon.png"))
        self.setFixedSize(1600, 920)

        self.user_id = None
        self.user_info = {}
        self.profile_page = None
        self.home_page = None
        self.is_camera_running = True
        self.is_admin = False
        self.admin_page = None

        self.init_database()
        self.show_login_window()

    def show_login_window(self):
        """显示登录窗口"""
        login_window = LoginWindow(self.db_manager, self)
        login_window.login_successful.connect(self.on_login_success)
        if login_window.exec() == 0:
            sys.exit(0)

    def on_login_success(self, user_id, user_info, is_admin=False):
        """登录成功"""
        self.user_id = user_id
        self.user_info = user_info
        self.is_admin = is_admin
        if is_admin:
            print(f"管理员登录成功: {user_info.get('name', '未知')} (ID: {user_id})")
        else:
            print(f"用户登录成功: {user_info.get('name', '未知')} (ID: {user_id})")
        self.initUI()

    def update_user_info(self, user_info):
        """更新用户信息"""
        self.user_info = user_info
        # 同步更新导航条头像和用户名
        self.update_nav_avatar()
        self.nav_user_name.setText(user_info.get('name', '用户'))
        self.nav_user_id.setText(f"ID: {self.user_id}")

    def init_database(self):
        """初始化数据库连接"""
        try:
            actual_password = "121212aaa"
            self.db_manager = DatabaseManager(
                host='localhost',
                user='root',
                password=actual_password,
                database='highknee_coach'
            )

            if self.db_manager.connection:
                self.db_manager.create_tables()
                print("数据库连接和表创建成功！")
            else:
                self.db_manager = None
                print("数据库连接失败，程序将继续运行但无法保存到数据库")

        except Exception as e:
            print(f"初始化数据库时出错: {e}")
            self.db_manager = None

    def initUI(self):
        self.setStyleSheet("""
            QMainWindow { background-color: #f0f2f5; }
            QPushButton { background-color: #0d6efd; color: white; border-radius: 8px; padding: 12px; font-weight: bold; font-size: 16px; border: none; }
            QPushButton:hover { background-color: #0a58ca; }
            QPushButton:disabled { background-color: #adb5bd; color: #ffffff; }
            QLabel#VideoArea { 
                background-color: #1a1a1a; 
                border: 3px solid #444; 
                border-radius: 16px;
                color: #888;
                font-size: 18px;
            }
            QFrame#ControlPanel { background-color: #ffffff; border-radius: 12px; border: 1px solid #e0e0e0; }
            QFrame#NavPanel { background-color: #ffffff; border-right: 1px solid #e0e0e0; }

            QPushButton#nav_btn {
                background-color: transparent;
                color: #555;
                border: none;
                border-radius: 8px;
                padding: 12px 10px;
                font-size: 14px;
                text-align: center;
            }
            QPushButton#nav_btn:hover {
                background-color: #e3f2fd;
            }
            QPushButton#nav_btn.active {
                background-color: #0d6efd;
                color: white;
            }

            QComboBox {
                font-size: 14px;
                padding: 8px;
                background-color: white;
                border: 1px solid #ced4da;
                border-radius: 6px;
                color: #333;
            }
            QComboBox QAbstractItemView {
                background-color: white;
                border: 1px solid #ced4da;
                selection-background-color: #0d6efd;
                selection-color: white;
                font-size: 14px;
            }
            QComboBox::drop-down { border: none; width: 0px; }
            QComboBox::down-arrow { image: none; width: 0px; height: 0px; }
        """)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self.create_nav_panel(main_layout)

        self.content_stack = QStackedWidget()
        main_layout.addWidget(self.content_stack, 1)

        if self.is_admin:
            # 管理员直接显示管理员中心
            self.create_admin_page()
        elif self.is_user_banned():
            # 被封号用户只能看个人中心
            self.create_home_page()
            self.create_profile_page_for_banned()
        else:
            self.create_home_page()

    def is_user_banned(self):
        """检查当前用户是否被封号"""
        if self.db_manager and self.user_id:
            return self.db_manager.is_user_banned(self.user_id)
        return False

    def create_nav_panel(self, main_layout):
        """创建导航面板 - 居中显示用户信息"""
        nav_panel = QFrame()
        nav_panel.setObjectName("NavPanel")
        nav_panel.setFixedWidth(130)
        nav_layout = QVBoxLayout(nav_panel)
        nav_layout.setContentsMargins(10, 0, 10, 0)
        nav_layout.setSpacing(6)

        # 顶部留白（居中）
        nav_layout.addStretch()

        # 用户信息区域
        user_info_widget = QWidget()
        user_info_layout = QVBoxLayout(user_info_widget)
        user_info_layout.setContentsMargins(0, 0, 0, 0)
        user_info_layout.setSpacing(4)
        user_info_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 圆形头像
        self.nav_avatar = RoundedAvatarLabel(65)
        self.update_nav_avatar()

        # 用户名
        self.nav_user_name = QLabel(self.user_info.get('name', '用户'))
        self.nav_user_name.setStyleSheet("font-size: 13px; font-weight: bold; color: #2c3e50; text-align: center;")
        self.nav_user_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.nav_user_name.setWordWrap(True)

        # 用户ID
        self.nav_user_id = QLabel(f"ID: {self.user_id}")
        self.nav_user_id.setStyleSheet("font-size: 11px; color: #7f8c8d; text-align: center;")
        self.nav_user_id.setAlignment(Qt.AlignmentFlag.AlignCenter)

        user_info_layout.addWidget(self.nav_avatar, alignment=Qt.AlignmentFlag.AlignCenter)
        user_info_layout.addWidget(self.nav_user_name)
        user_info_layout.addWidget(self.nav_user_id)

        nav_layout.addWidget(user_info_widget)

        nav_layout.addSpacing(30)

        # 导航按钮 - 管理员不显示主页按钮，被封号用户也不显示
        if not self.is_admin and not self.is_user_banned():
            self.nav_home = QPushButton("主页")
            self.nav_home.setObjectName("nav_btn active")
            self.nav_home.clicked.connect(lambda: self.switch_page(0))
            nav_layout.addWidget(self.nav_home)
        else:
            self.nav_home = None

        if self.is_admin:
            self.nav_profile = QPushButton("管理员中心")
        else:
            self.nav_profile = QPushButton("个人中心")
        self.nav_profile.setObjectName("nav_btn")
        self.nav_profile.clicked.connect(self.switch_to_profile_or_admin)
        nav_layout.addWidget(self.nav_profile)

        nav_layout.addStretch()

        # 底部按钮
        # 返回登录按钮 - 绿色背景
        login_btn = QPushButton("返回登录")
        login_btn.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px;
                font-size: 12px;
                font-weight: bold;
                text-align: center;
            }
            QPushButton:hover {
                background-color: #229954;
            }
        """)
        login_btn.clicked.connect(self.logout)
        nav_layout.addWidget(login_btn)

        # 退出系统按钮
        quit_btn = QPushButton("退出系统")
        quit_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(231, 76, 60, 0.15);
                color: #e74c3c;
                border: none;
                border-radius: 8px;
                padding: 10px;
                font-size: 12px;
                text-align: center;
            }
            QPushButton:hover {
                background-color: rgba(231, 76, 60, 0.25);
            }
        """)
        quit_btn.clicked.connect(self.quit_app)
        nav_layout.addWidget(quit_btn)

        main_layout.addWidget(nav_panel)

    def update_nav_avatar(self):
        """更新导航头像"""
        avatar_path = self.user_info.get('avatar_path')
        if avatar_path and os.path.exists(avatar_path):
            pixmap = QPixmap(avatar_path)
        else:
            pixmap = QPixmap(50, 50)
            pixmap.fill(QColor(100, 150, 255))
            painter = QPainter(pixmap)
            painter.setPen(Qt.white)
            painter.setFont(QFont("Arial", 18))
            name = self.user_info.get('name', 'U')
            painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, name[0].upper() if name else 'U')
            painter.end()

        self.nav_avatar.setPixmap(pixmap)

    def create_admin_page(self):
        """创建管理员中心页面"""
        self.admin_page = AdminPage(
            self.user_id,
            self.user_info,
            self.db_manager,
            main_window=self
        )
        self.content_stack.addWidget(self.admin_page)
        self.content_stack.setCurrentWidget(self.admin_page)

    def create_profile_page_for_banned(self):
        """为被封号用户创建个人中心页面（受限）"""
        self.profile_page = ProfilePage(
            self.user_id,
            self.user_info,
            self.db_manager,
            main_window=self,
            is_banned=True
        )
        self.content_stack.addWidget(self.profile_page)
        self.content_stack.setCurrentWidget(self.profile_page)

    def switch_to_profile_or_admin(self):
        """切换到个人中心或管理员中心"""
        if self.is_admin:
            self.switch_to_admin()
        else:
            self.switch_to_profile()

    def switch_to_admin(self):
        """切换到管理员中心"""
        if self.admin_page is None:
            self.admin_page = AdminPage(
                self.user_id,
                self.user_info,
                self.db_manager,
                main_window=self
            )
            self.content_stack.addWidget(self.admin_page)

        self.admin_page.load_data()
        self.content_stack.setCurrentWidget(self.admin_page)

    def switch_page(self, index):
        """切换页面"""
        # 恢复主页按钮样式
        if self.nav_home is not None:
            self.nav_home.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    color: #555;
                    border: none;
                    border-radius: 8px;
                    padding: 12px 10px;
                    font-size: 14px;
                    text-align: center;
                }
                QPushButton:hover {
                    background-color: #e3f2fd;
                }
                QPushButton#nav_home_active {
                    background-color: #0d6efd;
                    color: white;
                }
                QPushButton:hover#nav_home_active {
                    background-color: #0a58ca;
                }
            """)
            
            if index == 0:
                self.nav_home.setObjectName("nav_home_active")
                self.nav_home.style().unpolish(self.nav_home)
                self.nav_home.style().polish(self.nav_home)
            else:
                self.nav_home.setObjectName("")
        
        self.nav_profile.setProperty("class", "nav_btn")
        self.nav_profile.style().unpolish(self.nav_profile)
        self.nav_profile.style().polish(self.nav_profile)

        # 如果切换到主页且摄像头未运行，则启动
        if index == 0 and not self.is_camera_running:
            self.start_preview()
            self.is_camera_running = True

        self.content_stack.setCurrentIndex(index)

    def switch_to_profile(self):
        """切换到个人页面"""
        print("[DEBUG] switch_to_profile 开始")
        # 停止摄像头
        if self.is_camera_running and hasattr(self, 'camera_thread') and self.camera_thread is not None:
            print("[DEBUG] 停止摄像头线程...")
            self.camera_thread.stop()
            self.is_camera_running = False
            print("[DEBUG] 摄像头线程已停止")

        if self.profile_page is None:
            print("[DEBUG] 创建ProfilePage...")
            self.profile_page = ProfilePage(
                self.user_id,
                self.user_info,
                self.db_manager,
                main_window=self
            )
            print("[DEBUG] ProfilePage创建完成")
            self.content_stack.addWidget(self.profile_page)
            print("[DEBUG] ProfilePage已添加到stack")

        # 主页按钮去掉背景色
        if self.nav_home is not None:
            self.nav_home.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    color: #555;
                    border: none;
                    border-radius: 8px;
                    padding: 12px 10px;
                    font-size: 14px;
                    text-align: center;
                }
                QPushButton:hover {
                    background-color: #e3f2fd;
                }
            """)

        self.nav_profile.setProperty("class", "nav_btn active")
        self.nav_profile.style().unpolish(self.nav_profile)
        self.nav_profile.style().polish(self.nav_profile)

        print("[DEBUG] 开始加载数据...")
        self.profile_page.load_data()
        print("[DEBUG] load_data完成")
        self.profile_page.update_avatar_preview()
        print("[DEBUG] update_avatar完成")

        self.content_stack.setCurrentWidget(self.profile_page)
        print("[DEBUG] switch_to_profile 完成")

    def create_home_page(self):
        """创建主页"""
        self.home_page = QWidget()
        self.content_stack.addWidget(self.home_page)

        layout = QHBoxLayout(self.home_page)
        layout.setSpacing(10)
        layout.setContentsMargins(10, 10, 10, 10)

        # 左侧视频区域
        video_container = QVBoxLayout()
        video_container.setSpacing(10)

        self.video_label = QLabel("正在启动摄像头预览...")
        self.video_label.setObjectName("VideoArea")

        # 将最小宽度改小，防止超出屏幕被截断
        self.video_label.setMinimumSize(800, 520)

        #增加弹性策略，让它自动填满两边的空白空间
        self.video_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        #让 Label 完全透明，不画任何背景和边框
        self.video_label.setStyleSheet("""
                    QLabel#VideoArea { 
                        background-color: transparent; 
                        border: none; 
                        color: #888;
                        font-size: 18px;
                    }
                """)
        video_container.addWidget(self.video_label, 1)

        # 底部状态栏 - 更长更宽
        self.warning_box = QLabel("系统状态：就绪")
        self.warning_box.setStyleSheet("""
            background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #56ccf2, stop:1 #2f80ed);
            color: white;
            padding: 25px 50px;
            font-size: 30px;
            border-radius: 25px;
            font-weight: bold;
        """)
        self.warning_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        video_container.addWidget(self.warning_box)

        video_container_widget = QWidget()
        video_container_widget.setLayout(video_container)

        layout.addWidget(video_container_widget, 1)

        # 右侧控制面板
        control_panel = QFrame()
        control_panel.setObjectName("ControlPanel")
        control_panel.setFixedWidth(380)
        side_layout = QVBoxLayout(control_panel)
        side_layout.setContentsMargins(15, 15, 15, 15)
        side_layout.setSpacing(12)

        # 标题
        title = QLabel("控制面板")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #333; padding-bottom: 10px;")
        side_layout.addWidget(title)

        title1 = QLabel("<b>1. 选择输入设备</b>")
        title1.setStyleSheet("font-size: 16px; color: #444;")
        side_layout.addWidget(title1)

        self.cam_selector = QComboBox()
        self.refresh_cameras()
        side_layout.addWidget(self.cam_selector)

        self.cam_selector.currentIndexChanged.connect(self.restart_preview)

        title2 = QLabel("<b>2. 设置准备时间</b>")
        title2.setStyleSheet("font-size: 16px; color: #444;")
        side_layout.addWidget(title2)

        self.delay_selector = QComboBox()
        for i in range(5, 11): self.delay_selector.addItem(f"{i} 秒", i)
        side_layout.addWidget(self.delay_selector)

        title_training = QLabel("<b>3. 设置训练时长</b>")
        title_training.setStyleSheet("font-size: 16px; color: #444;")
        side_layout.addWidget(title_training)

        duration_container = QHBoxLayout()
        duration_container.setSpacing(5)

        self.duration_selector = QComboBox()
        self.duration_selector.addItem("1 分钟", 60)
        self.duration_selector.addItem("3 分钟", 180)
        self.duration_selector.addItem("5 分钟", 300)
        self.duration_selector.addItem("自定义", 0)
        self.duration_selector.currentIndexChanged.connect(self.on_duration_changed)
        duration_container.addWidget(self.duration_selector)

        self.custom_duration_input = QLineEdit()
        self.custom_duration_input.setPlaceholderText("分钟")
        self.custom_duration_input.setStyleSheet("font-size: 14px; padding: 8px; border: 1px solid #ced4da; border-radius: 5px; width: 60px;")
        self.custom_duration_input.hide()
        duration_container.addWidget(self.custom_duration_input)

        side_layout.addLayout(duration_container)

        side_layout.addSpacing(15)

        self.start_btn = QPushButton("开始实时监测")
        self.start_btn.clicked.connect(self.start_countdown_logic)
        side_layout.addWidget(self.start_btn)

        self.stop_btn = QPushButton("停止训练")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_session)
        side_layout.addWidget(self.stop_btn)

        side_layout.addSpacing(15)

        title3 = QLabel("<b>4. 实时运动看板</b>")
        title3.setStyleSheet("font-size: 16px; color: #444;")
        side_layout.addWidget(title3)

        self.score_display = QLabel("综合得分: --")
        self.score_display.setStyleSheet("font-size: 36px; color: #0d6efd; font-weight: bold;")
        side_layout.addWidget(self.score_display)

        self.metrics_label = QLabel(
            "计数: 0 次\n"
            "大腿抬升角度: 0°\n"
            "膝关节缓冲角: 0°\n"
            "躯干直立角: 0°\n"
            "动作节奏稳定性: --"
        )
        self.metrics_label.setStyleSheet("font-size: 28px; color: #555; line-height: 1.6;")
        side_layout.addWidget(self.metrics_label)

        side_layout.addSpacing(10)

        # 图像增强
        preprocessing_row = QHBoxLayout()
        preprocessing_label = QLabel("图像增强：")
        preprocessing_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #555;")

        self.preprocessing_checkbox = QCheckBox("启用")
        self.preprocessing_checkbox.setStyleSheet("font-size: 20px; color: #333;")
        self.preprocessing_checkbox.setChecked(False)
        self.preprocessing_checkbox.toggled.connect(self.toggle_preprocessing)

        preprocessing_row.addWidget(preprocessing_label)
        preprocessing_row.addWidget(self.preprocessing_checkbox)
        preprocessing_row.addStretch()
        side_layout.addLayout(preprocessing_row)

        # ======是否显示增强效果开关 ======
        show_enhanced_row = QHBoxLayout()
        show_enhanced_label = QLabel("显示增强画面：")
        show_enhanced_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #555;")

        self.show_enhanced_checkbox = QCheckBox("屏幕实时显示")
        self.show_enhanced_checkbox.setStyleSheet("font-size: 20px; color: #333;")
        self.show_enhanced_checkbox.setChecked(False)
        # 默认置灰禁用，只有开启了上面的“后台增强”，这个按钮才能点
        self.show_enhanced_checkbox.setEnabled(False)
        self.show_enhanced_checkbox.toggled.connect(self.toggle_show_enhanced)

        show_enhanced_row.addWidget(show_enhanced_label)
        show_enhanced_row.addWidget(self.show_enhanced_checkbox)
        show_enhanced_row.addStretch()
        side_layout.addLayout(show_enhanced_row)

        side_layout.addStretch()

        self.summary_btn = QPushButton("生成复盘视频")
        self.summary_btn.setEnabled(False)
        self.summary_btn.clicked.connect(self.generate_summary_video)
        side_layout.addWidget(self.summary_btn)

        layout.addWidget(control_panel)

        self.voice = VoiceAssistant()
        self.countdown_value = 0
        self.current_video_id = None
        self.training_duration = 0
        self.training_timer = None
        self.training_countdown_value = 0
        self.is_training_started = False
        self.video_recording_started = False

        self.start_preview()

    def on_duration_changed(self, index):
        duration = self.duration_selector.currentData()
        if duration == 0:
            if self.custom_duration_input:
                self.custom_duration_input.show()
                self.custom_duration_input.setFocus()
        else:
            if self.custom_duration_input:
                self.custom_duration_input.hide()

    def refresh_cameras(self):
        """使用OpenCV枚举可用摄像头"""
        available = []
        for idx in range(5):
            cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
            if cap.isOpened():
                available.append(idx)
                cap.release()
        if not available:
            self.cam_selector.addItem("未发现摄像头", -1)
        for idx in available:
            self.cam_selector.addItem(f"摄像头 {idx}", idx)

    def toggle_preprocessing(self, enabled):
        """控制底层是否使用增强图像"""
        if hasattr(self, 'camera_thread') and hasattr(self.camera_thread, 'preprocessor'):
            self.camera_thread.preprocessor.toggle(enabled)
            status = "启用" if enabled else "禁用"
            print(f"图像后台预处理已{status}")

        #联动控制：如果禁用了增强，显示的开关也要强制关闭并禁用
        if hasattr(self, 'show_enhanced_checkbox'):
            self.show_enhanced_checkbox.setEnabled(enabled)
            if not enabled:
                self.show_enhanced_checkbox.setChecked(False)

    def toggle_show_enhanced(self, enabled):
        """控制屏幕是否直接显示被增强过的“怪异”高对比度图像"""
        if hasattr(self, 'camera_thread') and self.camera_thread is not None:
            self.camera_thread.show_enhanced = enabled

    def start_preview(self):
        """启动摄像头预览"""
        if not hasattr(self, 'cam_selector'):
            return
        idx = self.cam_selector.currentIndex()
        if idx >= 0:
            self.camera_thread = VideoThread(idx, self.user_id)
            self.camera_thread.video_manager.db_manager = self.db_manager

            #启动线程时，同步当前的 UI 开关状态，防止切换摄像头后失效
            if hasattr(self, 'preprocessing_checkbox'):
                self.camera_thread.preprocessor.toggle(self.preprocessing_checkbox.isChecked())
            if hasattr(self, 'show_enhanced_checkbox'):
                self.camera_thread.show_enhanced = self.show_enhanced_checkbox.isChecked()

            self.camera_thread.change_pixmap_signal.connect(self.update_video_frame)
            self.camera_thread.update_data_signal.connect(self.update_ui_data)
            self.camera_thread.voice_signal.connect(self.voice.speak)
            self.camera_thread.start()

    def start_preview(self):
        if not hasattr(self, 'cam_selector'):
            return
        idx = self.cam_selector.currentIndex()
        if idx >= 0:
            self.camera_thread = VideoThread(idx, self.user_id)
            self.camera_thread.video_manager.db_manager = self.db_manager
            self.camera_thread.change_pixmap_signal.connect(self.update_video_frame)
            self.camera_thread.update_data_signal.connect(self.update_ui_data)
            self.camera_thread.voice_signal.connect(self.voice.speak)
            self.camera_thread.start()

    def restart_preview(self):
        # 使用正确的 hasattr 检查 camera_thread 而不是 thread
        if hasattr(self, 'camera_thread') and self.camera_thread is not None and self.camera_thread.isRunning():
            self.camera_thread.stop()
            self.camera_thread.wait()
        self.start_preview()

    def start_countdown_logic(self):
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.cam_selector.setEnabled(False)
        self.delay_selector.setEnabled(False)
        self.duration_selector.setEnabled(False)
        if self.custom_duration_input:
            self.custom_duration_input.setEnabled(False)
        self.summary_btn.setEnabled(False)

        duration = self.duration_selector.currentData()
        if duration == 0:
            try:
                custom_minutes = float(self.custom_duration_input.text()) if self.custom_duration_input else 0
                self.training_duration = int(custom_minutes * 60)
            except ValueError:
                self.training_duration = 60
        else:
            self.training_duration = duration

        self.training_countdown_value = self.training_duration
        self.countdown_value = self.delay_selector.currentData()
        self.is_training_started = False
        self.video_recording_started = False

        self.voice.speak("准备开始")

        # 不要立即开始检查，而是先给语音引擎 500ms 的启动时间
        # 这样能确保 is_speaking() 能够正确捕捉到“正在说话”的状态
        QTimer.singleShot(500, self.initiate_voice_check)

    def initiate_voice_check(self):
        """延迟半秒后才开始盯哨，避开引擎启动延迟"""
        self.check_voice_timer = QTimer(self)
        self.check_voice_timer.timeout.connect(self.wait_for_voice_done)
        self.check_voice_timer.start(100)

    def wait_for_voice_done(self):
        """智能检查：一旦语音播完，立即开启倒计时"""
        if not self.voice.is_speaking():
            self.check_voice_timer.stop()
            self.start_real_timer()  # 进入倒数数字环节[cite: 5]

    def start_real_timer(self):
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.process_countdown_tick)
        self.timer.start(1000)
        self.process_countdown_tick()

    def process_countdown_tick(self):
        if self.countdown_value > 0:
            self.voice.speak(str(self.countdown_value))
            self.countdown_value -= 1
        elif self.countdown_value == 0 and not self.is_training_started:
            self.timer.stop()
            self.countdown_value = -1
            self.is_training_started = True
            self.voice.speak("开始")

            # 使用正确的 hasattr 检查 camera_thread 而不是 thread
            if hasattr(self, 'camera_thread') and self.camera_thread is not None:
                if hasattr(self.camera_thread, 'processor') and hasattr(self.camera_thread.processor, 'reset'):
                    self.camera_thread.processor.reset()
                    self.camera_thread.processor.is_active = True  # 倒计时结束，开始记录帧数据
                self.camera_thread.is_recording = True
                self.video_recording_started = True

                self.camera_thread.video_manager.user_id = self.user_id
                self.current_video_id = self.camera_thread.video_manager.start_new_video('训练')

            self.warning_box.setText("正在监测中...")
            self.warning_box.setStyleSheet("""
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #ff6b6b, stop:1 #ee5a24);
                color: white;
                padding: 12px 20px;
                font-size: 20px;
                border-radius: 25px;
                font-weight: bold;
            """)

            self.training_timer = QTimer(self)
            self.training_timer.timeout.connect(self.process_training_tick)
            self.training_timer.start(1000)
            self.process_training_tick()

    def process_training_tick(self):
        if not self.is_training_started:
            return

        if self.training_countdown_value > 0:
            self.training_countdown_value -= 1

            if self.training_countdown_value <= 5:
                self.voice.speak(str(self.training_countdown_value))
        elif self.training_countdown_value == 0:
            self.training_timer.stop()
            self.voice.speak("训练结束")
            QTimer.singleShot(1000, self.stop_session)

    def stop_session(self):
        if hasattr(self, 'training_timer') and self.training_timer:
            self.training_timer.stop()

        if hasattr(self, 'timer') and self.timer:
            self.timer.stop()

        #使用正确的 hasattr 检查 camera_thread 而不是 thread
        if hasattr(self, 'camera_thread') and self.camera_thread is not None:
            self.camera_thread.is_recording = False
            if hasattr(self.camera_thread, 'processor'):
                self.camera_thread.processor.is_active = False  # 停止记录帧数据

        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.cam_selector.setEnabled(True)
        self.delay_selector.setEnabled(True)
        self.duration_selector.setEnabled(True)
        if self.custom_duration_input:
            self.custom_duration_input.setEnabled(True)

        if self.video_recording_started and hasattr(self, 'camera_thread') and hasattr(self.camera_thread, 'video_manager'):
            if hasattr(self, 'camera_thread') and hasattr(self.camera_thread, 'processor') and self.db_manager:
                frame_records = self.camera_thread.processor.frame_records
                try:
                    cursor = self.db_manager.connection.cursor()
                    for frame_idx, frame_data in frame_records.items():
                        query = """
                                                    INSERT INTO frame_scores
                                                    (video_id, frame_idx, score, feedback, thigh_angle, knee_angle, trunk_angle, cv_value, is_action_peak)
                                                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                                                """
                        # 获取帧数据
                        score_val = frame_data.get('score')
                        thigh_angle = frame_data.get('thigh_angle')
                        knee_angle = frame_data.get('knee_angle')
                        trunk_angle = frame_data.get('trunk_angle')
                        cv_value = frame_data.get('cv_value')
                        is_action_peak = frame_data.get('is_action_peak', False)

                        # 构建参数元组
                        params = (
                            self.current_video_id,
                            frame_idx,
                            score_val,
                            frame_data.get('feedback', ''),
                            thigh_angle if thigh_angle is not None else 0,
                            knee_angle if knee_angle is not None else 0,
                            trunk_angle if trunk_angle is not None else 0,
                            cv_value if cv_value is not None else 0.0,
                            is_action_peak  # 写入真理标签
                        )
                        cursor.execute(query, params)
                    self.db_manager.connection.commit()
                    cursor.close()
                    print(f"已批量存储 {len(frame_records)} 条帧数据到数据库")
                    self.calculate_and_save_final_score()

                except Exception as e:
                    print(f"批量存储帧数据时出错: {e}")

            save_dir = os.path.join(os.getcwd(), "recordings")
            if not os.path.exists(save_dir):
                os.makedirs(save_dir)

            if self.current_video_id:
                path = os.path.join(save_dir, f"{self.current_video_id}_训练.avi")
            else:
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                path = os.path.join(save_dir, f"训练_{timestamp}.avi")

            # 【修复】使用正确的 hasattr 检查 camera_thread 而不是 thread
            frame_count = 0
            if hasattr(self, 'camera_thread') and hasattr(self.camera_thread, 'processor'):
                frame_count = len(self.camera_thread.processor.frame_records)
                duration = frame_count / 30

            success = self.camera_thread.video_manager.save_original_video(path, duration, frame_count)

            if success:
                CustomMessageBox.information(self, "保存成功",
                    f"训练视频已保存至：{path}\n\n"
                    f"视频ID：{self.current_video_id}\n"
                    "现在可以点击【生成复盘视频】按钮来生成复盘视频。")

                self.summary_btn.setEnabled(True)
                self.saved_video_path = path
            else:
                CustomMessageBox.warning(self, "保存失败", "无法保存训练视频。")

        self.warning_box.setText("系统状态：就绪")
        self.warning_box.setStyleSheet("""
            background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #56ccf2, stop:1 #2f80ed);
            color: white;
            padding: 12px 20px;
            font-size: 20px;
            border-radius: 25px;
            font-weight: bold;
        """)

    def calculate_and_save_final_score(self):
        if not self.db_manager or not self.current_video_id:
            return

        try:
            frame_scores = self.db_manager.get_frame_scores(self.current_video_id)
            valid_scores = [score_data.get('score', 0) for frame_idx, score_data in frame_scores.items()
                          if score_data.get('score', 0) > 0]

            if valid_scores:
                final_score = sum(valid_scores) / len(valid_scores)
                final_score = round(final_score, 2)
                self.db_manager.update_video_final_score(self.current_video_id, final_score)
                print(f"已计算并保存最终得分: {final_score} (有效帧数: {len(valid_scores)})")

        except Exception as e:
            print(f"计算最终得分时出错: {e}")

    def generate_summary_video(self):
        # 【修复】使用正确的 hasattr 检查 camera_thread 而不是 thread
        if not hasattr(self, 'camera_thread') or not hasattr(self.camera_thread, 'video_manager'):
            CustomMessageBox.warning(self, "错误", "无法生成复盘视频：视频数据未初始化。")
            return

        if not hasattr(self, 'saved_video_path') or not self.current_video_id:
            CustomMessageBox.warning(self, "错误", "请先保存训练视频。")
            return

        self.warning_box.setText("正在生成复盘视频...")
        self.warning_box.setStyleSheet("""
            background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f093fb, stop:1 #f5576c);
            color: white;
            padding: 12px 20px;
            font-size: 20px;
            border-radius: 25px;
            font-weight: bold;
        """)

        try:
            summary_path = self.saved_video_path.replace(".avi", "_复盘.avi")

            processor = self.camera_thread.processor
            best_idx = processor.best_frame_idx
            worst_idx = processor.worst_frame_idx

            res = self.camera_thread.video_manager.generate_summary(
                summary_path,
                self.current_video_id,
                best_idx,
                worst_idx
            )

            #生成复盘视频后，插入一条新的复盘视频记录到数据库
            if self.db_manager:
                # 生成复盘视频ID（基于训练视频ID，添加 "_复盘" 后缀）
                # 由于 generate_video_id 返回的是 0405001 格式（无后缀），需要手动添加后缀
                review_video_id = f"{self.current_video_id}_复盘"
                
                # 获取训练视频的时长和帧数
                cursor = self.db_manager.connection.cursor()
                cursor.execute("SELECT duration, frame_count, final_score FROM videos WHERE id = %s", 
                             (self.current_video_id,))
                result = cursor.fetchone()
                cursor.close()
                
                duration = result[0] if result else None
                frame_count = result[1] if result else None
                final_score = result[2] if result else None
                
                # 计算复盘视频时长（约为原视频的1/3）
                summary_duration = duration / 3 if duration else None
                
                # 插入复盘视频记录
                self.db_manager.insert_video(
                    video_id=review_video_id,
                    filename=os.path.basename(summary_path),
                    video_type='复盘',
                    duration=summary_duration,
                    frame_count=None,
                    user_id=self.user_id,
                    final_score=final_score,
                    summary_path=summary_path
                )
                print(f"已插入复盘视频记录: {review_video_id}")

            CustomMessageBox.information(self, "复盘视频生成完成",
                f"复盘视频已生成：\n{summary_path}\n\n{res}")

            self.warning_box.setText("复盘视频生成完成")
            self.warning_box.setStyleSheet("""
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #11998e, stop:1 #38ef7d);
                color: white;
                padding: 12px 20px;
                font-size: 20px;
                border-radius: 25px;
                font-weight: bold;
            """)

        except Exception as e:
            CustomMessageBox.warning(self, "错误", f"生成复盘视频时出错：{str(e)}")
            self.warning_box.setText("复盘视频生成失败")
            self.warning_box.setStyleSheet("""
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #eb3349, stop:1 #f45c43);
                color: white;
                padding: 12px 20px;
                font-size: 20px;
                border-radius: 25px;
                font-weight: bold;
            """)

    def update_video_frame(self, frame):
        h, w, _ = frame.shape

        # ====== OpenCV 绘制倒计时文字逻辑======
        if self.countdown_value > 0:
            text = str(self.countdown_value)
            cv2.putText(frame, text, (w // 2 - 50, h // 2 + 50), cv2.FONT_HERSHEY_SIMPLEX, 10, (0, 0, 0), 25)
            cv2.putText(frame, text, (w // 2 - 50, h // 2 + 50), cv2.FONT_HERSHEY_SIMPLEX, 10, (255, 255, 255), 20)

        if hasattr(self, 'is_training_started') and self.is_training_started and self.training_countdown_value > 0:
            minutes = self.training_countdown_value // 60
            seconds = self.training_countdown_value % 60
            countdown_text = f"{minutes:02d}:{seconds:02d}"

            if self.training_countdown_value <= 5:
                cv2.putText(frame, str(self.training_countdown_value), (w // 2 - 50, h // 2 + 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 10, (255, 0, 0), 25)
                cv2.putText(frame, str(self.training_countdown_value), (w // 2 - 50, h // 2 + 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 10, (255, 255, 255), 20)
            else:
                cv2.putText(frame, countdown_text, (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 0, 0), 5)
                cv2.putText(frame, countdown_text, (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 4)

        # ====== 图像转换与完美圆角渲染逻辑 ======
        h, w, ch = frame.shape
        img = QImage(frame.data, w, h, ch * w, QImage.Format.Format_RGB888).rgbSwapped()

        # 获取 Label 的实际大小
        target_size = self.video_label.size()
        if target_size.width() <= 0: return

        # 创建一个带圆角的透明画布，防止背景露白
        final_render = QPixmap(target_size)
        final_render.fill(Qt.GlobalColor.transparent)  # 透明底色

        painter = QPainter(final_render)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)  # 开启抗锯齿，让边缘更丝滑

        # 核心：绘制圆角裁剪路径
        path = QPainterPath()
        # 稍微往里收一点点 (减去 2 像素)，给后面的边框留出完美的绘制空间
        rect = QRectF(1, 1, target_size.width() - 2, target_size.height() - 2)
        path.addRoundedRect(rect, 20, 20)
        painter.setClipPath(path)

        # 先给画布铺一层底色（对应你的深色背景）
        painter.fillPath(path, QColor(26, 26, 26))

        # 缩放并居中绘制视频内容
        pixmap = QPixmap.fromImage(img).scaled(
            target_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        x = (target_size.width() - pixmap.width()) // 2
        y = (target_size.height() - pixmap.height()) // 2
        painter.drawPixmap(x, y, pixmap)

        # 解除裁剪限制，用 QPainter 亲手画一圈完美的抗锯齿边框！
        painter.setClipping(False)
        pen = QPen(QColor("#444"))  # 边框颜色
        pen.setWidth(3)  # 边框粗细 3px
        painter.setPen(pen)
        painter.setBrush(Qt.GlobalColor.transparent)
        # 坐标偏移 1.5 像素，能保证 3px 的边框线最锐利清晰，彻底盖住那层直角虚影
        painter.drawRoundedRect(QRectF(1.5, 1.5, target_size.width() - 3, target_size.height() - 3), 20, 20)

        painter.end()

        # ====== 应用最终渲染结果 ======
        self.video_label.setPixmap(final_render)

    def update_ui_data(self, count, metrics, feedback, warning):
        score = metrics.get('score', 0)
        thigh_angle = int(metrics.get('thigh_angle', 0))
        knee_angle = int(metrics.get('knee_angle', 0))
        trunk_angle = int(metrics.get('trunk_angle', 0))
        cv_value = metrics.get('cv_value', 0.0)

        cv_display = f"{cv_value:.2f}" if cv_value > 0 else "--"

        self.score_display.setText(f"综合得分: {score}")

        self.metrics_label.setText(
            f"计数: {count} 次\n"
            f"大腿抬升角度: {thigh_angle}°\n"
            f"膝关节缓冲角: {knee_angle}°\n"
            f"躯干直立角: {trunk_angle}°\n"
            f"动作节奏稳定性: {cv_display}"
        )

        if warning:
            self.warning_box.setText(f"⚠️ {warning}")
            self.warning_box.setStyleSheet("""
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #ff416c, stop:1 #ff4b2b);
                color: white;
                padding: 12px 20px;
                font-size: 20px;
                border-radius: 25px;
                font-weight: bold;
            """)
        elif feedback:
            self.warning_box.setText(f"💡 {feedback}")
            self.warning_box.setStyleSheet("""
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f6d365, stop:1 #fda085);
                color: #333;
                padding: 12px 20px;
                font-size: 20px;
                border-radius: 25px;
                font-weight: bold;
            """)
        else:
            self.warning_box.setText("动作非常标准")
            self.warning_box.setStyleSheet("""
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #11998e, stop:1 #38ef7d);
                color: white;
                padding: 12px 20px;
                font-size: 20px;
                border-radius: 25px;
                font-weight: bold;
            """)

    def quit_app(self):
        """直接退出整个程序"""
        # 【修复】使用正确的 hasattr 检查 camera_thread 而不是 thread
        if hasattr(self, 'camera_thread') and self.camera_thread is not None:
            self.camera_thread.stop()
        if self.db_manager:
            self.db_manager.close()
        QApplication.quit()

    def show_login_window(self):
        """显示登录窗口"""
        # 停止摄像头
        if hasattr(self, 'camera_thread') and self.camera_thread is not None:
            self.camera_thread.stop()
            self.is_camera_running = False

        # 清空用户信息
        self.user_id = None
        self.user_info = {}
        self.profile_page = None

        # 清空页面（如果已创建）
        if hasattr(self, 'content_stack') and self.content_stack is not None:
            while self.content_stack.count() > 0:
                widget = self.content_stack.widget(0)
                self.content_stack.removeWidget(widget)
                widget.deleteLater()
            self.home_page = None

        # 如果登录窗口已存在，重用它
        if hasattr(self, 'login_window') and self.login_window is not None:
            # 重置登录窗口状态
            self.login_window.reset()
            # 重新连接信号（防止重复连接）
            try:
                self.login_window.login_successful.disconnect(self.on_login_success)
            except:
                pass
            self.login_window.login_successful.connect(self.on_login_success)
            self.login_window.exec()
        else:
            # 首次创建登录窗口
            self.login_window = LoginWindow(self.db_manager)
            self.login_window.login_successful.connect(self.on_login_success)
            self.login_window.exec()
        
        # 登录窗口关闭后，检查是否已登录，如果没有则退出
        if not self.user_id:
            QApplication.quit()

    def logout(self):
        """退出登录 - 返回登录界面"""
        # 重置状态
        self.is_admin = False
        self.profile_page = None
        self.admin_page = None
        self.home_page = None
        self.is_camera_running = True

        # 停止摄像头
        if hasattr(self, 'camera_thread') and self.camera_thread is not None:
            try:
                self.camera_thread.stop()
            except:
                pass

        self.show_login_window()

    def return_to_login(self):
        """注销账户后返回登录界面"""
        self.is_admin = False
        self.profile_page = None
        self.admin_page = None
        self.home_page = None
        self.is_camera_running = True

        if hasattr(self, 'camera_thread') and self.camera_thread is not None:
            try:
                self.camera_thread.stop()
            except:
                pass

        self.show_login_window()

    def closeEvent(self, event):
        if hasattr(self, 'db_manager') and self.db_manager is not None:
            try:
                if hasattr(self.db_manager, 'connection') and self.db_manager.connection:
                    self.db_manager.close()
            except:
                pass

        # 使用正确的 hasattr 检查 camera_thread 而不是 thread
        if hasattr(self, 'camera_thread') and self.camera_thread is not None:
            try:
                self.camera_thread.stop()
            except:
                pass

        event.accept()


if __name__ == "__main__":
    # 全局异常捕获，帮助定位C++层崩溃前的Python错误
    def _global_excepthook(exc_type, exc_value, exc_tb):
        import traceback
        print("=" * 50)
        print("未捕获的Python异常:")
        traceback.print_exception(exc_type, exc_value, exc_tb)
        print("=" * 50)
    sys.excepthook = _global_excepthook

    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
