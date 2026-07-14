import os
import sys
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QFrame, QScrollArea, QComboBox,
    QLineEdit, QFileDialog, QGridLayout, QGroupBox,
    QTabWidget, QDialog, QSlider, QGraphicsDropShadowEffect
)
from PySide6.QtCore import Qt, QSize, QRectF
from PySide6.QtGui import QFont, QPixmap, QPainter, QColor, QPen, QPainterPath
from avatar_crop_dialog import AvatarCropDialog


class CustomMessageBox(QDialog):
    """自定义消息对话框 - 统一风格"""
    
    @staticmethod
    def information(parent, title, message):
        box = CustomMessageBox(parent, title, message, "info")
        return box.exec()
    
    @staticmethod
    def warning(parent, title, message):
        box = CustomMessageBox(parent, title, message, "warning")
        return box.exec()
    
    @staticmethod
    def question(parent, title, message):
        box = CustomMessageBox(parent, title, message, "question")
        return box.exec()
    
    def __init__(self, parent, title, message, msg_type="info"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setFixedSize(380, 200)
        self.setModal(True)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        
        # 根据类型设置颜色
        colors = {
            "info": ("#07c160", "rgb(9, 187, 97)"),
            "warning": ("#faad14", "rgb(250, 173, 20)"),
            "question": ("#1890ff", "rgb(24, 144, 255)")
        }
        color, bg_color = colors.get(msg_type, colors["info"])
        
        self.setStyleSheet(f"""
            QDialog {{
                background-color: white;
                border-radius: 12px;
                border: none;
            }}
        """)
        
        # 添加阴影效果
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 50))
        shadow.setOffset(0, 4)
        self.setGraphicsEffect(shadow)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 20)
        layout.setSpacing(15)
        
        # 仅文字消息，去掉图标
        msg_label = QLabel(message)
        msg_label.setStyleSheet("""
            font-size: 18px;
            color: #333;
            background-color: transparent;
            line-height: 1.6;
        """)
        msg_label.setWordWrap(True)
        msg_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        layout.addWidget(msg_label, stretch=1)
        
        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        if msg_type == "question":
            self.yes_btn = QPushButton("确定")
            self.yes_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {color};
                    color: white;
                    border: none;
                    border-radius: 6px;
                    padding: 10px 30px;
                    font-size: 14px;
                    font-weight: bold;
                }}
                QPushButton:hover {{
                    opacity: 0.9;
                }}
            """)
            self.yes_btn.clicked.connect(self.accept)
            
            self.no_btn = QPushButton("取消")
            self.no_btn.setStyleSheet("""
                QPushButton {
                    background-color: #e5e5e5;
                    color: #333;
                    border: none;
                    border-radius: 6px;
                    padding: 10px 30px;
                    font-size: 14px;
                }
                QPushButton:hover {
                    background-color: #d5d5d5;
                }
            """)
            self.no_btn.clicked.connect(self.reject)
            
            btn_layout.addWidget(self.no_btn)
            btn_layout.addWidget(self.yes_btn)
        else:
            self.ok_btn = QPushButton("确定")
            self.ok_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {color};
                    color: white;
                    border: none;
                    border-radius: 6px;
                    padding: 10px 40px;
                    font-size: 14px;
                    font-weight: bold;
                }}
                QPushButton:hover {{
                    opacity: 0.9;
                }}
            """)
            self.ok_btn.clicked.connect(self.accept)
            btn_layout.addWidget(self.ok_btn)
        
        layout.addLayout(btn_layout)


class ChartWidget(QWidget):
    """自定义曲线图组件"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = []
        self.color = QColor(0, 123, 255)
        self.background_color = QColor(255, 255, 255, 0)  # 透明背景
        self.grid_color = QColor(200, 200, 200, 150)
        self.setMinimumHeight(180)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def set_data(self, data, color=None):
        self.data = data
        if color:
            self.color = color
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return

        painter.fillRect(0, 0, w, h, self.background_color)

        margin_left, margin_right, margin_top, margin_bottom = 50, 20, 15, 30
        chart_w = w - margin_left - margin_right
        chart_h = h - margin_top - margin_bottom

        if not self.data or chart_w <= 0 or chart_h <= 0:
            painter.setPen(QColor(150, 150, 150))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "暂无数据")
            return

        painter.setPen(self.grid_color)
        for i in range(5):
            y = margin_top + chart_h * i / 4
            painter.drawLine(margin_left, y, w - margin_right, y)

        x_values = [d[0] for d in self.data]
        y_values = [d[1] for d in self.data]
        y_min, y_max = min(y_values), max(y_values)

        y_range = y_max - y_min if y_max != y_min else 1
        y_min -= y_range * 0.1
        y_max = 100
        y_range = y_max - y_min

        painter.setPen(QColor(100, 100, 100))
        for i in range(5):
            y_val = y_min + y_range * (4 - i) / 4
            y_pos = margin_top + chart_h * i / 4
            painter.drawText(5, y_pos + 5, f"{y_val:.0f}")
            painter.setPen(self.grid_color)
            painter.drawLine(margin_left, y_pos, w - margin_right, y_pos)
            painter.setPen(QColor(100, 100, 100))

        if len(x_values) > 0:
            x_step = max(1, len(x_values) // 5)
            for i in range(0, len(x_values), x_step):
                x_pos = margin_left + chart_w * i / (len(x_values) - 1) if len(x_values) > 1 else margin_left
                painter.drawText(int(x_pos) - 10, h - 8, f"{x_values[i]:.0f}")

        def to_chart_pos(x, y):
            if len(self.data) > 1:
                chart_x = margin_left + chart_w * x_values.index(x) / (len(x_values) - 1)
            else:
                chart_x = margin_left + chart_w / 2
            chart_y = margin_top + chart_h * (1 - (y - y_min) / y_range)
            return chart_x, chart_y

        if len(self.data) >= 2:
            painter.setPen(QPen(self.color, 2))
            points = [to_chart_pos(d[0], d[1]) for d in self.data]
            for i in range(len(points) - 1):
                painter.drawLine(int(points[i][0]), int(points[i][1]),
                                  int(points[i + 1][0]), int(points[i + 1][1]))

        painter.setPen(QPen(self.color, 2))
        for i, (x, y) in enumerate(self.data):
            px, py = to_chart_pos(x, y)
            painter.drawEllipse(int(px) - 4, int(py) - 4, 8, 8)


class RealtimeChartWidget(QWidget):
    """实时得分曲线图"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.frame_scores = []  # [(frame_idx, score), ...] - score may be None
        self.fps = 30  # 默认帧率
        self.frame_count = 0  # 总帧数
        self.color = QColor(220, 53, 69)  # 红色曲线
        self.fill_color = QColor(220, 53, 69, 50)  # 半透明红色填充
        self.background_color = QColor(255, 255, 255, 0)  # 透明背景
        self.grid_color = QColor(200, 200, 200, 150)
        self.null_color = QColor(180, 180, 180, 100)  # 未检测区间的颜色
        self.setMinimumHeight(180)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def set_data(self, data, fps=30, frame_count=0):
        """
        设置曲线数据
        data: [(frame_idx, score), ...] - score may be None for undetected frames
        fps: 视频帧率
        frame_count: 总帧数
        """
        self.frame_scores = data
        self.fps = fps
        self.frame_count = frame_count if frame_count > 0 else (len(data) if data else 0)
        self.update()

    def clear(self):
        self.frame_scores = []
        self.frame_count = 0
        self.update()

    def get_time_from_frame(self, frame_idx):
        """将帧索引转换为时间（秒）"""
        if self.fps > 0 and self.frame_count > 0:
            return frame_idx / self.fps
        return 0

    def get_total_duration(self):
        """获取视频总时长（秒）"""
        if self.fps > 0 and self.frame_count > 0:
            return self.frame_count / self.fps
        return 60  # 默认60秒

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return

        painter.fillRect(0, 0, w, h, self.background_color)

        margin_left, margin_right, margin_top, margin_bottom = 50, 20, 10, 30
        chart_w = w - margin_left - margin_right
        chart_h = h - margin_top - margin_bottom

        if not self.frame_scores or chart_w <= 0 or chart_h <= 0:
            painter.setPen(QColor(150, 150, 150))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "请选择训练记录查看实时得分曲线")
            return

        # 绘制网格
        painter.setPen(self.grid_color)
        for i in range(5):
            y = margin_top + chart_h * i / 4
            painter.drawLine(margin_left, y, w - margin_right, y)

        frame_indices = [d[0] for d in self.frame_scores]
        y_min, y_max = 0, 100

        # 绘制Y轴标签和网格线
        painter.setPen(QColor(100, 100, 100))
        for i in range(5):
            y_val = 100 - i * 25
            y_pos = margin_top + chart_h * i / 4
            painter.drawText(5, y_pos + 5, f"{y_val}")
            painter.setPen(self.grid_color)
            painter.drawLine(margin_left, y_pos, w - margin_right, y_pos)
            painter.setPen(QColor(100, 100, 100))

        # 绘制X轴时间标签
        if len(frame_indices) > 0:
            total_duration = self.get_total_duration()
            time_labels = [0, total_duration * 0.25, total_duration * 0.5, total_duration * 0.75, total_duration]
            for i, t in enumerate(time_labels):
                if total_duration > 0:
                    x_ratio = i / 4
                else:
                    x_ratio = i / 4
                x_pos = margin_left + chart_w * x_ratio
                painter.drawText(int(x_pos) - 15, h - 8, f"{int(t)}s")

        def to_chart_pos(frame_idx, score):
            """将帧索引转换为图表上的坐标"""
            score = score if score is not None else 0  # None显示为0
            total_duration = self.get_total_duration()
            if len(self.frame_scores) > 1 and total_duration > 0:
                time_sec = self.get_time_from_frame(frame_idx)
                chart_x = margin_left + chart_w * time_sec / total_duration
            else:
                chart_x = margin_left + chart_w / 2
            chart_y = margin_top + chart_h * (1 - score / 100)
            return chart_x, chart_y

        # 收集所有点（包括None值的点）
        all_points = []
        for i, (frame_idx, score) in enumerate(self.frame_scores):
            px, py = to_chart_pos(frame_idx, score)
            all_points.append((px, py, score is not None, score if score is not None else 0))

        # 绘制填充区域（渐变效果）
        if len(all_points) >= 2:
            path = QPainterPath()
            path.moveTo(all_points[0][0], margin_top + chart_h)
            
            # 收集所有有效点用于绘制填充
            valid_points_for_fill = [(p[0], p[1]) for p in all_points if p[2]]
            
            if valid_points_for_fill:
                # 从第一个有效点向下到基线
                path.lineTo(valid_points_for_fill[0][0], margin_top + chart_h)
                
                # 绘制到第一个有效点
                path.lineTo(valid_points_for_fill[0][0], valid_points_for_fill[0][1])
                
                # 依次连接所有有效点
                for i in range(1, len(valid_points_for_fill)):
                    path.lineTo(valid_points_for_fill[i][0], valid_points_for_fill[i][1])
                
                # 回到基线形成闭合
                path.lineTo(valid_points_for_fill[-1][0], margin_top + chart_h)
                
                # 填充
                painter.fillPath(path, self.fill_color)

        # 绘制曲线，处理 None 值（未检测到人的帧）
        # 分段绘制有效曲线
        valid_segments = []
        current_segment = []
        
        for i, (px, py, is_valid, score) in enumerate(all_points):
            if is_valid:
                current_segment.append((px, py, score))
            else:
                if current_segment:
                    valid_segments.append(current_segment)
                    current_segment = []
        
        if current_segment:
            valid_segments.append(current_segment)
        
        # 绘制每段有效曲线
        for segment in valid_segments:
            if len(segment) >= 2:
                # 主曲线
                painter.setPen(QPen(self.color, 2.5))
                for i in range(len(segment) - 1):
                    x1, y1, _ = segment[i]
                    x2, y2, _ = segment[i + 1]
                    painter.drawLine(int(x1), int(y1), int(x2), int(y2))
            elif len(segment) == 1:
                # 单个点
                x, y, _ = segment[0]
                painter.setPen(QPen(self.color, 2.5))
                painter.drawEllipse(int(x) - 4, int(y) - 4, 8, 8)
        
        # 绘制数据点（采样显示避免太密集）
        step = max(1, len([p for p in all_points if p[2]]) // 30)
        valid_display_points = [(px, py, score) for px, py, is_valid, score in all_points if is_valid]
        
        painter.setBrush(self.color)
        for i, (px, py, score) in enumerate(valid_display_points):
            if i % step == 0 or i == len(valid_display_points) - 1:
                painter.setPen(QPen(self.color, 2))
                painter.drawEllipse(int(px) - 3, int(py) - 3, 6, 6)


class ProfilePage(QWidget):
    """个人页面 - 美化版"""
    def __init__(self, user_id, user_info, db_manager, main_window=None, is_banned=False):
        super().__init__()
        self.user_id = user_id
        self.user_info = dict(user_info)
        self.db_manager = db_manager
        self.main_window = main_window
        self.is_banned = is_banned
        self.training_videos = []
        self.realtime_chart = RealtimeChartWidget()
        self.history_chart = ChartWidget()
        self.init_ui()

    def init_ui(self):
        self.setStyleSheet("""
            QWidget {
                background-color: transparent;
            }
            QLabel#section_title {
                font-size: 18px;
                font-weight: bold;
                color: #2c3e50;
                padding: 5px 0;
            }
            QLabel#card_title {
                font-size: 14px;
                font-weight: bold;
                color: #34495e;
                padding: 5px 0;
            }
            QLabel#stat_number {
                font-size: 32px;
                font-weight: bold;
                color: #3498db;
            }
            QLabel#stat_label {
                font-size: 13px;
                color: #7f8c8d;
            }
            QPushButton#primary_btn {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #3498db, stop:1 #2980b9);
                color: white;
                border-radius: 8px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
                border: none;
            }
            QPushButton#primary_btn:hover {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #2980b9, stop:1 #2471a3);
            }
            QPushButton#success_btn {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #27ae60, stop:1 #229954);
                color: white;
                border-radius: 8px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
                border: none;
            }
            QPushButton#success_btn:hover {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #229954, stop:1 #1e8449);
            }
            QPushButton#danger_btn {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #e74c3c, stop:1 #c0392b);
                color: white;
                border-radius: 8px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
                border: none;
            }
            QPushButton#danger_btn:hover {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #c0392b, stop:1 #a93226);
            }
            QPushButton#secondary_btn {
                background-color: #95a5a6;
                color: white;
                border-radius: 8px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
                border: none;
            }
            QPushButton#secondary_btn:hover {
                background-color: #7f8c8d;
            }
            QListWidget {
                border: 1px solid #e8e8e8;
                border-radius: 8px;
                background-color: #fafafa;
                padding: 5px;
                outline: none;
            }
            QListWidget::item {
                padding: 10px 12px;
                font-size: 13px;
                color: #2c3e50;
                border-radius: 6px;
                margin: 2px 0;
                background-color: white;
                border: 1px solid #ecf0f1;
            }
            QListWidget::item:selected {
                background-color: #3498db;
                color: white;
                border-color: #2980b9;
            }
            QListWidget::item:hover:!selected {
                background-color: #e8f4fc;
                border-color: #3498db;
            }
            QFrame#card {
                background-color: transparent;
                border-radius: 12px;
                border: 1px solid transparent;
            }
            QFrame#stat_card {
                background: transparent;
                border-radius: 12px;
                border: 1px solid transparent;
                padding: 15px;
            }
            QTabWidget::pane {
                border: none;
                background-color: transparent;
            }
            QTabBar::tab {
                padding: 8px 16px;
                background-color: #f0f0f0;
                border: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                font-size: 13px;
                color: #666;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background-color: white;
                color: #3498db;
                font-weight: bold;
            }
            QTabBar::tab:hover:!selected {
                background-color: #e8e8e8;
            }
            QLineEdit {
                font-size: 14px;
                padding: 10px;
                border: 2px solid #dcdde1;
                border-radius: 8px;
                background-color: transparent;
                color: #2c3e50;
            }
            QLineEdit:focus {
                border: 2px solid #3498db;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 10, 20, 20)
        main_layout.setSpacing(15)

        # 标题区域
        header_widget = QWidget()
        header_widget.setStyleSheet("""
            background-color: white;
            border-radius: 12px;
            padding: 10px 20px;
        """)
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        
        title = QLabel("个人中心")
        title.setStyleSheet("font-size: 26px; font-weight: bold; color: #1a1a1a;")
        header_layout.addWidget(title)
        header_layout.addStretch()
        
        main_layout.addWidget(header_widget)

        # 统计卡片行
        stats_row = QHBoxLayout()
        stats_row.setSpacing(15)

        self.total_training_card = self.create_stat_card("总训练次数", "0", "#3498db")
        self.avg_score_card = self.create_stat_card("平均得分", "0", "#27ae60")
        self.latest_score_card = self.create_stat_card("最近得分", "--", "#9b59b6")
        self.max_score_card = self.create_stat_card("最高得分", "--", "#e67e22")
        self.min_score_card = self.create_stat_card("最低得分", "--", "#e74c3c")

        # 个性签名显示（在统计卡片右边，无背景）
        self.quote_label_main = QLabel()
        self.quote_label_main.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        self.quote_label_main.setStyleSheet("""
            QLabel {
                color: #000000;
                font-size: 40px;
                font-weight: bold;
            }
        """)

        # 1. 先添加所有的统计卡片
        stats_row.addWidget(self.total_training_card)
        stats_row.addWidget(self.avg_score_card)
        stats_row.addWidget(self.latest_score_card)
        stats_row.addWidget(self.max_score_card)
        stats_row.addWidget(self.min_score_card)

        # 在卡片和个签之间加一个“弹簧”
        # 这个 Stretch 会吃掉左边剩余的一半空间
        stats_row.addStretch(1)

        # 3. 设置个签的居中属性
        self.quote_label_main.setAlignment(Qt.AlignmentFlag.AlignCenter)  # 文本内部居中
        stats_row.addWidget(self.quote_label_main)

        #  在个签右边再加一个同样的“弹簧”
        # 左右两个 Stretch 力量抵消，个签就会在空白区域的正中心
        stats_row.addStretch(1)

        main_layout.addLayout(stats_row)

        # 内容区域
        content_layout = QVBoxLayout()
        content_layout.setSpacing(15)

        # 上排
        top_row = QHBoxLayout()
        top_row.setSpacing(15)

        # 视频记录
        video_section = QFrame()
        video_section.setObjectName("card")
        video_section.setStyleSheet("""
            QFrame#card {
                background-color: white;
                border-radius: 12px;
                border: 1px solid #e8e8e8;
            }
        """)
        video_layout = QVBoxLayout(video_section)
        video_layout.setContentsMargins(12, 0, 12, 12)
        video_layout.setSpacing(8)

        video_title = QLabel("训练记录")
        video_title.setObjectName("section_title")
        video_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #2c3e50; padding: 8px 0 5px 0; margin: 0;")
        video_layout.addWidget(video_title)

        self.video_tabs = QTabWidget()
        self.video_tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #e8e8e8;
                border-radius: 6px;
                background-color: #fafafa;
            }
            QTabBar::tab {
                padding: 8px 16px;
                font-size: 13px;
            }
        """)

        self.training_list = QListWidget()
        self.training_list.itemDoubleClicked.connect(self.on_training_double_clicked)
        self.training_list.setMinimumHeight(150)
        self.video_tabs.addTab(self.training_list, "训练视频")

        self.review_list = QListWidget()
        self.review_list.setMinimumHeight(150)
        self.video_tabs.addTab(self.review_list, "复盘视频")

        video_layout.addWidget(self.video_tabs)

        # 选择查看按钮行
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        
        # 查看详情按钮
        self.view_detail_btn = QPushButton("查看详情")
        self.view_detail_btn.setObjectName("primary_btn")
        self.view_detail_btn.setEnabled(False)  # 默认禁用，需要选中视频才能点击
        self.view_detail_btn.clicked.connect(self.select_and_view)
        btn_row.addWidget(self.view_detail_btn)
        
        # 删除记录按钮
        self.delete_record_btn = QPushButton("删除记录")
        self.delete_record_btn.setObjectName("danger_btn")
        self.delete_record_btn.setEnabled(False)  # 默认禁用，需要选中视频才能点击
        self.delete_record_btn.clicked.connect(self.delete_selected_record)
        btn_row.addWidget(self.delete_record_btn)
        
        video_layout.addLayout(btn_row)

        top_row.addWidget(video_section, 1)

        # 历史曲线
        chart_section = QFrame()
        chart_section.setObjectName("card")
        chart_section.setStyleSheet("""
            QFrame#card {
                background-color: white;
                border-radius: 12px;
                border: 1px solid #e8e8e8;
            }
        """)
        chart_layout = QVBoxLayout(chart_section)
        chart_layout.setContentsMargins(10, 10, 10, 10)
        chart_layout.setSpacing(3)

        chart_title = QLabel("历史得分曲线")
        chart_title.setObjectName("section_title")
        chart_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #2c3e50; padding: 0; margin: 0;")
        chart_layout.addWidget(chart_title)

        self.history_chart.setMinimumHeight(130)
        # self.history_chart.setMaximumHeight(180)
        chart_layout.addWidget(self.history_chart, 1)

        top_row.addWidget(chart_section, 1)

        content_layout.addLayout(top_row)

        # 下排
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(15)

        # 实时曲线
        realtime_section = QFrame()
        realtime_section.setObjectName("card")
        realtime_section.setStyleSheet("""
            QFrame#card {
                background-color: white;
                border-radius: 12px;
                border: 1px solid #e8e8e8;
            }
        """)
        realtime_layout = QVBoxLayout(realtime_section)
        realtime_layout.setContentsMargins(10, 10, 10, 10)
        realtime_layout.setSpacing(3)

        # 标题和选择按钮行
        realtime_header = QHBoxLayout()
        realtime_header.setSpacing(10)
        realtime_header.setContentsMargins(0, 0, 0, 0)

        realtime_title = QLabel("单次训练实时得分曲线")
        realtime_title.setObjectName("section_title")
        realtime_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #2c3e50; padding: 0; margin: 0;")
        realtime_header.addWidget(realtime_title, 1)

        self.select_realtime_btn = QPushButton("选择视频")
        self.select_realtime_btn.setObjectName("primary_btn")
        self.select_realtime_btn.setFixedSize(110, 38)
        self.select_realtime_btn.clicked.connect(self.on_select_realtime_video)
        realtime_header.addWidget(self.select_realtime_btn)

        realtime_layout.addLayout(realtime_header)

        self.realtime_chart.setMinimumHeight(130)
        # self.realtime_chart.setMaximumHeight(180)
        realtime_layout.addWidget(self.realtime_chart, 1)

        bottom_row.addWidget(realtime_section, 1)

        # 信息管理
        profile_section = QFrame()
        profile_section.setObjectName("card")
        profile_section.setStyleSheet("""
            QFrame#card {
                background-color: white;
                border-radius: 12px;
                border: 1px solid #e8e8e8;
            }
        """)
        profile_layout = QVBoxLayout(profile_section)
        profile_layout.setContentsMargins(10, 5, 10, 10)
        profile_layout.setSpacing(8)

        profile_title = QLabel("个人信息管理")
        profile_title.setObjectName("section_title")
        profile_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #2c3e50; padding: 0 0 5px 0;")
        profile_layout.addWidget(profile_title)

        # 头像和更换按钮 - 左侧头像，右侧是个性签名和按钮
        avatar_layout = QHBoxLayout()
        avatar_layout.setSpacing(20)
        avatar_layout.setContentsMargins(0, 5, 0, 5)

        self.avatar_preview = RoundedAvatarLabel(120)
        self.avatar_preview.setFixedSize(120, 120)
        self.update_avatar_preview()

        # 右侧内容区域：个签显示 + 按钮
        right_content_layout = QVBoxLayout()
        right_content_layout.setSpacing(15)
        right_content_layout.setContentsMargins(0, 0, 0, 0)
        right_content_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        # 个签显示区域（无背景框）
        self.quote_label = QLabel()
        self.quote_label.setWordWrap(True)
        self.quote_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.quote_label.setStyleSheet("""
            font-size: 24px;
            color: black;
            font-weight: bold;
            padding: 10px;
        """)
        self.update_quote_display()
        right_content_layout.addWidget(self.quote_label)

        # 按钮行
        btn_row_layout = QHBoxLayout()
        btn_row_layout.setSpacing(10)
        btn_row_layout.setContentsMargins(0, 0, 0, 0)

        avatar_btn = QPushButton("更换头像")
        avatar_btn.setObjectName("secondary_btn")
        avatar_btn.setFixedSize(100, 36)
        avatar_btn.clicked.connect(self.change_avatar)
        if self.is_banned:
            avatar_btn.setEnabled(False)

        edit_quote_btn = QPushButton("修改个签")
        edit_quote_btn.setObjectName("secondary_btn")
        edit_quote_btn.setFixedSize(100, 36)
        edit_quote_btn.clicked.connect(self.edit_quote)
        if self.is_banned:
            edit_quote_btn.setEnabled(False)

        btn_row_layout.addWidget(avatar_btn)
        btn_row_layout.addWidget(edit_quote_btn)

        # 注销账户按钮 - 被封号用户和管理员不显示
        if not self.is_banned:
            delete_account_btn = QPushButton("注销账户")
            delete_account_btn.setObjectName("danger_btn")
            delete_account_btn.setFixedSize(100, 36)
            delete_account_btn.clicked.connect(self.delete_account)
            btn_row_layout.addWidget(delete_account_btn)

        btn_row_layout.addStretch()

        right_content_layout.addLayout(btn_row_layout)

        avatar_layout.addWidget(self.avatar_preview)
        avatar_layout.addLayout(right_content_layout, 1)
        profile_layout.addLayout(avatar_layout)

        # 姓名
        name_layout = QHBoxLayout()
        name_label = QLabel("姓名:")
        name_label.setStyleSheet("font-size: 14px; color: #555;")
        name_layout.addWidget(name_label)
        self.name_input = QLineEdit()
        self.name_input.setText(self.user_info.get('name', ''))
        self.name_input.setPlaceholderText("输入新姓名")
        self.name_input.setStyleSheet("""
            QLineEdit {
                font-size: 14px;
                padding: 8px;
                border: 1px solid #dcdde1;
                border-radius: 6px;
                background-color: transparent;
                color: #2c3e50;
            }
            QLineEdit:focus {
                border: 1px solid #3498db;
            }
        """)
        save_name_btn = QPushButton("保存")
        save_name_btn.setObjectName("success_btn")
        save_name_btn.clicked.connect(self.save_name)
        if self.is_banned:
            self.name_input.setEnabled(False)
            save_name_btn.setEnabled(False)
        name_layout.addWidget(self.name_input, 1)
        name_layout.addWidget(save_name_btn)
        profile_layout.addLayout(name_layout)

        # 账号ID
        user_id_label = QLabel(f"账号ID: {self.user_id}")
        user_id_label.setStyleSheet("font-size: 14px; color: #555; padding: 5px 0;")
        profile_layout.addWidget(user_id_label)

        # 注册时间
        created_label = QLabel(f"注册时间: {self.user_info.get('created_at', '未知')}")
        created_label.setStyleSheet("font-size: 14px; color: #555; padding: 5px 0;")
        profile_layout.addWidget(created_label)

        profile_layout.addStretch()

        # 退出登录
        logout_btn = QPushButton("退出登录")
        logout_btn.setObjectName("danger_btn")
        logout_btn.setFixedHeight(40)
        logout_btn.clicked.connect(self.logout)
        profile_layout.addWidget(logout_btn)

        bottom_row.addWidget(profile_section, 1)

        content_layout.addLayout(bottom_row)

        main_layout.addLayout(content_layout)

        # 初始化选择监听器 - 监听列表选择变化以启用/禁用按钮
        self.training_list.itemSelectionChanged.connect(self.on_video_selection_changed)
        self.review_list.itemSelectionChanged.connect(self.on_video_selection_changed)

        self.load_data()

    def create_stat_card(self, label, value, color):
        card = QFrame()
        card.setObjectName("stat_card")
        card.setStyleSheet(f"""
            QFrame#stat_card {{
                background-color: white;
                border-radius: 12px;
                border: 2px solid {color};
                padding: 12px 15px;
            }}
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        value_label = QLabel(value)
        value_label.setObjectName("stat_number")
        value_label.setStyleSheet(f"color: {color};")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        label_label = QLabel(label)
        label_label.setObjectName("stat_label")
        label_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(value_label)
        layout.addWidget(label_label)

        return card

    def update_avatar_preview(self):
        if hasattr(self, 'avatar_preview'):
            avatar_path = self.user_info.get('avatar_path')
            if avatar_path and os.path.exists(avatar_path):
                pixmap = QPixmap(avatar_path)
            else:
                pixmap = QPixmap(80, 80)
                pixmap.fill(QColor(52, 152, 219))
                painter = QPainter(pixmap)
                painter.setPen(Qt.white)
                painter.setFont(QFont("Arial", 30))
                name = self.user_info.get('name', 'U')
                painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, name[0].upper() if name else 'U')
                painter.end()
            self.avatar_preview.setPixmap(pixmap)

    def change_avatar(self):
        if self.is_banned:
            CustomMessageBox.warning(self, "提示", "您的账号已被封禁，无法修改头像")
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择头像图片", "",
            "图片文件 (*.png *.jpg *.jpeg *.bmp *.gif)"
        )

        if file_path:
            # 打开裁剪对话框
            crop_dialog = AvatarCropDialog(file_path, self)
            crop_dialog.avatar_selected.connect(self.on_avatar_cropped)
            crop_dialog.exec()

    def on_avatar_cropped(self, cropped_pixmap):
        """头像裁剪完成"""
        # 保存头像
        app_avatar_dir = os.path.join(os.getcwd(), "avatars")
        if not os.path.exists(app_avatar_dir):
            os.makedirs(app_avatar_dir)

        new_path = os.path.join(app_avatar_dir, f"{self.user_id}_avatar.png")
        cropped_pixmap.save(new_path)

        # 更新数据库
        if self.db_manager:
            self.db_manager.update_user_avatar(self.user_id, new_path)
            self.user_info['avatar_path'] = new_path

        # 同步更新主窗口头像
        if self.main_window:
            self.main_window.update_user_info(self.user_info)

        # 更新预览
        self.update_avatar_preview()

        CustomMessageBox.information(self, "成功", "头像已更新！")

    def save_name(self):
        new_name = self.name_input.text().strip()
        if not new_name:
            CustomMessageBox.warning(self, "提示", "请输入姓名")
            return

        if new_name == self.user_info.get('name'):
            return

        if self.is_banned:
            CustomMessageBox.warning(self, "提示", "您的账号已被封禁，无法修改姓名")
            return

        if self.db_manager:
            # 检查名字是否已被占用（包括所有普通用户和管理员）
            if self.db_manager.check_name_exists(new_name, exclude_user_id=self.user_id):
                CustomMessageBox.warning(self, "提示", "该名字已被占用，修改失败")
                return

            success = self.db_manager.update_user_name(self.user_id, new_name)
            if success:
                self.user_info['name'] = new_name
                CustomMessageBox.information(self, "成功", "姓名已更新！")
                if self.main_window:
                    self.main_window.update_user_info(self.user_info)
            else:
                CustomMessageBox.warning(self, "错误", "该姓名已被使用，请更换")
        else:
            self.user_info['name'] = new_name

    def edit_quote(self):
        """修个签"""
        if self.is_banned:
            CustomMessageBox.warning(self, "提示", "该账户已被封号，无法修改个性签名")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("修改个性签名")
        dialog.setFixedSize(450, 180)
        dialog.setModal(True)
        dialog.setStyleSheet("""
            QDialog {
                background-color: white;
            }
            QLabel {
                color: #2c3e50;
            }
        """)

        layout = QVBoxLayout(dialog)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 15)

        label = QLabel("请输入您的个性签名：")
        label.setStyleSheet("font-size: 14px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(label)

        input_widget = QLineEdit()
        input_widget.setPlaceholderText("例如：每天进步一点点，成功就在眼前！")
        # 获取当前个签（去掉emoji和引号）
        current_quote = self.quote_label.text().replace('" ''" ''" ', '').strip('"')
        input_widget.setText(current_quote)
        input_widget.setStyleSheet("""
            QLineEdit {
                font-size: 15px;
                padding: 12px;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                background-color: white;
            }
            QLineEdit:focus {
                border: 2px solid #3498db;
            }
        """)
        layout.addWidget(input_widget)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        save_btn = QPushButton("保存")
        save_btn.setObjectName("primary_btn")
        save_btn.setFixedSize(90, 36)
        save_btn.clicked.connect(lambda: self.save_quote(dialog, input_widget))
        btn_layout.addWidget(save_btn)

        cancel_btn = QPushButton("取消")
        cancel_btn.setObjectName("secondary_btn")
        cancel_btn.setFixedSize(90, 36)
        cancel_btn.clicked.connect(dialog.reject)
        btn_layout.addWidget(cancel_btn)

        layout.addLayout(btn_layout)

        dialog.exec()

    def save_quote(self, dialog, input_widget):
        """保存个签"""
        quote = input_widget.text().strip()
        if not quote:
            CustomMessageBox.warning(self, "提示", "请输入个性签名内容")
            return

        if self.db_manager:
            success = self.db_manager.save_user_quote(self.user_id, quote)
            if success:
                self.update_quote_display()
                CustomMessageBox.information(self, "成功", "个性签名已更新！")
                dialog.accept()
            else:
                CustomMessageBox.warning(self, "错误", "保存失败，请重试")
        else:
            self.update_quote_display()
            CustomMessageBox.information(self, "成功", "个性签名已更新！")
            dialog.accept()

    def update_quote_display(self):
        """更新个签显示"""
        quote = "加油！坚持下去就是胜利！"
        if self.db_manager:
            db_quote = self.db_manager.get_user_quote(self.user_id)
            if db_quote:
                quote = db_quote

        # 更新个签显示
        self.quote_label.setText(quote)
        self.quote_label_main.setText(quote)

    def load_data(self):
        if not self.db_manager:
            return

        self.training_videos = self.db_manager.get_training_videos(self.user_id)
        self.update_training_list()

        review_videos = self.db_manager.get_review_videos(self.user_id)
        self.update_review_list(review_videos)

        self.load_stats()
        self.load_history_chart()
        self.update_quote_display()

    def update_training_list(self):
        self.training_list.clear()
        for video in self.training_videos:
            date = video.get('created_at', '未知')
            score = video.get('final_score')
            score_str = f"{score:.1f}" if score is not None else "未评分"
            item_text = f"训练 {video['id']} | {date} | 得分: {score_str}"
            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, video)
            self.training_list.addItem(item)

    def update_review_list(self, videos):
        self.review_list.clear()
        for video in videos:
            date = video.get('created_at', '未知')
            item_text = f"复盘 {video['id']} | {date}"
            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, video)
            self.review_list.addItem(item)

    def load_stats(self):
        stats = self.db_manager.get_user_training_stats(self.user_id)

        total_card = self.total_training_card.findChild(QLabel, "stat_number")
        if total_card:
            total_card.setText(str(stats['total_trainings']))

        avg_card = self.avg_score_card.findChild(QLabel, "stat_number")
        if avg_card:
            avg_card.setText(f"{stats['average_score']:.1f}")

        latest_card = self.latest_score_card.findChild(QLabel, "stat_number")
        if latest_card and stats['scores']:
            latest_card.setText(f"{stats['scores'][-1]['score']:.1f}")

        max_card = self.max_score_card.findChild(QLabel, "stat_number")
        if max_card:
            max_card.setText(f"{stats['max_score']:.1f}")

        min_card = self.min_score_card.findChild(QLabel, "stat_number")
        if min_card:
            min_card.setText(f"{stats['min_score']:.1f}")

    def load_history_chart(self):
        stats = self.db_manager.get_user_training_stats(self.user_id)
        scores = stats['scores']

        if not scores:
            return

        data = [(i + 1, s['score']) for i, s in enumerate(scores)]
        self.history_chart.set_data(data, QColor(52, 152, 219))

    def select_and_view(self):
        """选择并查看训练记录"""
        if self.video_tabs.currentIndex() == 0:
            current_list = self.training_list
        else:
            current_list = self.review_list

        current_item = current_list.currentItem()
        if not current_item:
            CustomMessageBox.information(self, "提示", "请先在列表中选择一条训练记录")
            return

        video = current_item.data(Qt.ItemDataRole.UserRole)
        if not video:
            return

        # 获取视频路径
        video_dir = os.path.join(os.getcwd(), "recordings")
        video_path = os.path.join(video_dir, video['filename'])

        # 显示实时得分曲线
        video_id = video['id']
        frame_scores = self.db_manager.get_realtime_scores_for_chart(video_id)
        # 获取视频信息用于计算时间轴
        frame_count = video.get('frame_count')
        if frame_count is None:
            frame_count = len(frame_scores) if frame_scores else 0

        duration = video.get('duration')
        if duration is None or duration <= 0:
            duration = 60  # 默认60秒

        fps = frame_count / duration if duration > 0 else 30
        self.realtime_chart.set_data(frame_scores, fps=fps, frame_count=frame_count)

        # 如果视频存在则播放
        if os.path.exists(video_path):
            import subprocess
            import sys
            if sys.platform == 'win32':
                os.startfile(video_path)
            elif sys.platform == 'darwin':
                subprocess.run(['open', video_path])
            else:
                subprocess.run(['xdg-open', video_path])
        else:
            CustomMessageBox.warning(self, "提示", f"视频文件不存在:\n{video_path}")

    def on_training_double_clicked(self, item):
        """双击选择训练记录"""
        self.on_training_selected(item)

    def on_training_selected(self, item):
        video = item.data(Qt.ItemDataRole.UserRole)
        if video:
            video_id = video['id']
            frame_scores = self.db_manager.get_realtime_scores_for_chart(video_id)
            # 获取视频信息用于计算时间轴
            frame_count = video.get('frame_count')
            if frame_count is None:
                frame_count = len(frame_scores) if frame_scores else 0

            duration = video.get('duration')
            if duration is None or duration <= 0:
                duration = 60  # 默认60秒

            fps = frame_count / duration if duration > 0 else 30
            self.realtime_chart.set_data(frame_scores, fps=fps, frame_count=frame_count)

    def on_select_realtime_video(self):
        """从实时曲线区域选择视频更新曲线"""
        if self.video_tabs.currentIndex() == 0:
            current_list = self.training_list
        else:
            current_list = self.review_list

        current_item = current_list.currentItem()
        if not current_item:
            CustomMessageBox.information(self, "提示", "请先在上方列表中选择一条训练记录")
            return

        video = current_item.data(Qt.ItemDataRole.UserRole)
        if not video:
            return

        video_id = video['id']
        frame_scores = self.db_manager.get_realtime_scores_for_chart(video_id)
        # 获取视频信息用于计算时间轴
        frame_count = video.get('frame_count')
        if frame_count is None:
            frame_count = len(frame_scores) if frame_scores else 0

        duration = video.get('duration')
        if duration is None or duration <= 0:
            duration = 60  # 默认60秒

        fps = frame_count / duration if duration > 0 else 30
        self.realtime_chart.set_data(frame_scores, fps=fps, frame_count=frame_count)

    def play_selected_video(self):
        if self.video_tabs.currentIndex() == 0:
            current_list = self.training_list
        else:
            current_list = self.review_list

        current_item = current_list.currentItem()
        if not current_item:
            CustomMessageBox.information(self, "提示", "请先选择要播放的视频")
            return

        video = current_item.data(Qt.ItemDataRole.UserRole)
        if not video:
            return

        video_dir = os.path.join(os.getcwd(), "recordings")
        video_path = os.path.join(video_dir, video['filename'])

        if not os.path.exists(video_path):
            CustomMessageBox.warning(self, "错误", f"视频文件不存在:\n{video_path}")
            return

        import subprocess
        import sys
        if sys.platform == 'win32':
            os.startfile(video_path)
        elif sys.platform == 'darwin':
            subprocess.run(['open', video_path])
        else:
            subprocess.run(['xdg-open', video_path])

    def delete_account(self):
        """注销账户 - 删除用户所有数据"""
        reply = CustomMessageBox.question(
            self, "确认注销",
            "警告：此操作将永久删除您的账户及所有相关数据！\n\n"
            "将删除的内容包括：\n"
            "账户登录信息\n"
            "所有训练视频记录\n"
            "所有复盘视频记录\n"
            "头像文件\n\n"
            "此操作不可恢复，确定要注销吗？"
        )

        if reply:
            # 执行删除
            if self.db_manager:
                success = self.db_manager.delete_user(self.user_id)
                if success:
                    # 返回登录界面
                    if self.main_window:
                        self.main_window.return_to_login()
                else:
                    CustomMessageBox.warning(
                        self, "注销失败",
                        "删除账户时出现错误，请重试。"
                    )
            else:
                # 没有数据库时，返回登录界面
                if self.main_window:
                    self.main_window.return_to_login()
                import sys
                sys.exit(0)

    def on_video_selection_changed(self):
        """视频列表选择变化时更新按钮状态"""
        # 检查训练列表和复盘列表是否有选中项
        has_training_selection = len(self.training_list.selectedItems()) > 0
        has_review_selection = len(self.review_list.selectedItems()) > 0
        
        has_selection = has_training_selection or has_review_selection
        
        # 启用/禁用查看详情和删除记录按钮
        self.view_detail_btn.setEnabled(has_selection)
        self.delete_record_btn.setEnabled(has_selection)

    def delete_selected_record(self):
        """删除选中的训练或复盘记录"""
        # 确定当前选中的列表
        if self.video_tabs.currentIndex() == 0:
            current_list = self.training_list
        else:
            current_list = self.review_list

        current_item = current_list.currentItem()
        if not current_item:
            CustomMessageBox.information(self, "提示", "请先在列表中选择要删除的训练记录")
            return

        video = current_item.data(Qt.ItemDataRole.UserRole)
        if not video:
            return

        video_id = video['id']
        video_type = video.get('video_type', '训练')
        
        # 确认删除对话框
        reply = CustomMessageBox.question(
            self, "确认删除",
            f"确定要删除这条{video_type}记录吗？\n\n"
            f"将删除的内容包括：\n"
            f"{video_type}视频文件\n"
            f"所有帧得分数据\n"
            f"关联的复盘视频\n\n"
            f"此操作不可恢复，确定要删除吗？"
        )

        if not reply:
            return

        # 执行删除
        if self.db_manager:
            success = self.db_manager.delete_video(video_id)
            if success:
                CustomMessageBox.information(self, "删除成功", f"{video_type}记录已成功删除！")
                # 刷新列表和历史曲线
                self.load_data()
                # 清空实时曲线显示
                self.realtime_chart.clear()
            else:
                CustomMessageBox.warning(self, "删除失败", "删除记录时出现错误，请重试。")
        else:
            CustomMessageBox.warning(self, "错误", "数据库连接失败，无法删除记录。")

    def logout(self):
        """退出登录 - 返回登录界面"""
        reply = CustomMessageBox.question(
            self, "确认退出",
            "确定要退出当前账号吗？\n退出后将返回登录界面。"
        )

        if reply:  # CustomMessageBox.question returns True on accept
            if self.main_window:
                self.main_window.logout()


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
            path = QPainterPath()
            path.addEllipse(QRectF(self.rect()))
            painter.setClipPath(path)
            scaled = self._pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)
