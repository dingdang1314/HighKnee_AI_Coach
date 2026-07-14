import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QLineEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QDialog, QGraphicsDropShadowEffect, QAbstractItemView, QFileDialog
)
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QFont, QPixmap, QPainter, QColor, QPainterPath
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

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 50))
        shadow.setOffset(0, 4)
        self.setGraphicsEffect(shadow)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 20)
        layout.setSpacing(15)

        # 纯文字消息，去掉图标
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

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        if msg_type == "question":
            self.yes_btn = QPushButton("是")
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

            self.no_btn = QPushButton("否")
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
            ok_btn = QPushButton("确定")
            ok_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {bg_color};
                    color: white;
                    border-radius: 6px;
                    padding: 10px 40px;
                    font-size: 14px;
                    font-weight: bold;
                    border: none;
                }}
                QPushButton:hover {{
                    opacity: 0.9;
                }}
            """)
            ok_btn.clicked.connect(self.accept)
            btn_layout.addWidget(ok_btn)

        layout.addLayout(btn_layout)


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


class AdminPage(QWidget):
    """管理员中心页面"""
    def __init__(self, user_id, user_info, db_manager, main_window=None):
        super().__init__()
        self.user_id = user_id
        self.user_info = dict(user_info)
        self.db_manager = db_manager
        self.main_window = main_window
        self.users_data = []
        self.current_sort = 'avg_score'  # 默认按平均得分排序
        self.sort_desc = True  # 默认从高到低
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
            QPushButton#sort_btn {
                background-color: #f0f0f0;
                color: #555;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12px;
                border: 1px solid #ddd;
                font-weight: bold;
            }
            QPushButton#sort_btn:hover {
                background-color: #e0e0e0;
            }
            QPushButton#sort_btn_active {
                background-color: #3498db;
                color: white;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12px;
                border: none;
                font-weight: bold;
            }
            QPushButton#sort_btn_active:hover {
                background-color: #2980b9;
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
            QTableWidget {
                border: 1px solid #e8e8e8;
                border-radius: 8px;
                background-color: #fafafa;
                gridline-color: #eee;
                font-size: 13px;
            }
            QTableWidget::item {
                padding: 6px 10px;
                color: #2c3e50;
            }
            QTableWidget::item:selected {
                background-color: #3498db;
                color: white;
            }
            QHeaderView::section {
                background-color: #f5f6fa;
                color: #2c3e50;
                font-weight: bold;
                font-size: 13px;
                padding: 8px;
                border: 1px solid #e8e8e8;
                border-radius: 0;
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

        title = QLabel("管理员中心")
        title.setStyleSheet("font-size: 26px; font-weight: bold; color: #1a1a1a;")
        header_layout.addWidget(title)
        header_layout.addStretch()

        main_layout.addWidget(header_widget)

        # 统计卡片行
        stats_row = QHBoxLayout()
        stats_row.setSpacing(15)

        self.user_count_card = self.create_stat_card("用户总数", "0", "#3498db")
        self.total_training_card = self.create_stat_card("总训练次数", "0", "#27ae60")
        self.max_training_card = self.create_stat_card("最高训练次数", "0", "#9b59b6")
        self.highest_avg_card = self.create_stat_card("平均得分最高", "0", "#e67e22")
        self.lowest_avg_card = self.create_stat_card("平均得分最低", "0", "#e74c3c")
        self.overall_avg_card = self.create_stat_card("总平均分", "0", "#1abc9c")

        # 个性签名显示
        self.quote_label_main = QLabel()
        self.quote_label_main.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        self.quote_label_main.setStyleSheet("""
            QLabel {
                color: #000000;
                font-size: 40px;
                font-weight: bold;
            }
        """)

        stats_row.addWidget(self.user_count_card)
        stats_row.addWidget(self.total_training_card)
        stats_row.addWidget(self.max_training_card)
        stats_row.addWidget(self.highest_avg_card)
        stats_row.addWidget(self.lowest_avg_card)
        stats_row.addWidget(self.overall_avg_card)

        stats_row.addStretch(1)
        self.quote_label_main.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stats_row.addWidget(self.quote_label_main)
        stats_row.addStretch(1)

        main_layout.addLayout(stats_row)

        # ============================================================
        #左侧用户管理（占满高度） + 右侧排行榜+个人信息
        # 左右两列布局
        # ============================================================
        content_layout = QHBoxLayout()
        content_layout.setSpacing(15)

        # ==========已注册用户列表（合并上下两格，占满高度） ==========
        user_section = QFrame()
        user_section.setObjectName("card")
        user_section.setStyleSheet("""
            QFrame#card {
                background-color: white;
                border-radius: 12px;
                border: 1px solid #e8e8e8;
            }
        """)
        user_layout = QVBoxLayout(user_section)
        user_layout.setContentsMargins(12, 0, 12, 12)
        user_layout.setSpacing(8)

        user_title = QLabel("已注册用户")
        user_title.setObjectName("section_title")
        user_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #2c3e50; padding: 8px 0 5px 0; margin: 0;")
        user_layout.addWidget(user_title)

        # 用户表格
        self.user_table = QTableWidget()
        self.user_table.setColumnCount(7)
        self.user_table.setHorizontalHeaderLabels(["头像", "姓名", "ID", "总训练次数", "最高得分", "最低得分", "平均得分"])
        self.user_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.user_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.user_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.user_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.user_table.verticalHeader().setVisible(False)
        self.user_table.verticalHeader().setDefaultSectionSize(60)  # 【修改点】默认行高增大以容纳头像
        user_layout.addWidget(self.user_table, 1)  # 【修改点】stretch=1 让表格占满剩余空间

        # 封号、解封、删除按钮放在合并框底部
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.ban_btn = QPushButton("封号")
        self.ban_btn.setObjectName("danger_btn")
        self.ban_btn.setEnabled(False)
        self.ban_btn.clicked.connect(self.ban_selected_user)
        btn_row.addWidget(self.ban_btn)

        self.unban_btn = QPushButton("解封")
        self.unban_btn.setObjectName("success_btn")
        self.unban_btn.setEnabled(False)
        self.unban_btn.clicked.connect(self.unban_selected_user)
        btn_row.addWidget(self.unban_btn)

        self.delete_btn = QPushButton("删除用户")
        self.delete_btn.setObjectName("danger_btn")
        self.delete_btn.setEnabled(False)
        self.delete_btn.clicked.connect(self.delete_selected_user)
        btn_row.addWidget(self.delete_btn)

        btn_row.addStretch()
        user_layout.addLayout(btn_row)

        content_layout.addWidget(user_section, 1)

        # ========== 右侧：排行榜 + 个人信息管理 ==========
        right_layout = QVBoxLayout()
        right_layout.setSpacing(15)

        # 右侧上部：排行榜
        leaderboard_section = QFrame()
        leaderboard_section.setObjectName("card")
        leaderboard_section.setStyleSheet("""
            QFrame#card {
                background-color: white;
                border-radius: 12px;
                border: 1px solid #e8e8e8;
            }
        """)
        leaderboard_layout = QVBoxLayout(leaderboard_section)
        leaderboard_layout.setContentsMargins(12, 0, 12, 12)
        leaderboard_layout.setSpacing(8)

        # 排行榜标题和排序按钮
        leaderboard_header = QHBoxLayout()
        leaderboard_header.setSpacing(8)

        leaderboard_title = QLabel("排行榜")
        leaderboard_title.setObjectName("section_title")
        leaderboard_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #2c3e50; padding: 8px 0 5px 0; margin: 0;")
        leaderboard_header.addWidget(leaderboard_title)

        leaderboard_header.addStretch()

        # 排序按钮
        self.sort_avg_btn = QPushButton("按平均得分")
        self.sort_avg_btn.setObjectName("sort_btn_active")
        self.sort_avg_btn.setFixedHeight(28)
        self.sort_avg_btn.clicked.connect(lambda: self.sort_leaderboard('avg_score'))
        leaderboard_header.addWidget(self.sort_avg_btn)

        self.sort_max_btn = QPushButton("按最高得分")
        self.sort_max_btn.setObjectName("sort_btn")
        self.sort_max_btn.setFixedHeight(28)
        self.sort_max_btn.clicked.connect(lambda: self.sort_leaderboard('max_score'))
        leaderboard_header.addWidget(self.sort_max_btn)

        self.sort_min_btn = QPushButton("按最低得分")
        self.sort_min_btn.setObjectName("sort_btn")
        self.sort_min_btn.setFixedHeight(28)
        self.sort_min_btn.clicked.connect(lambda: self.sort_leaderboard('min_score'))
        leaderboard_header.addWidget(self.sort_min_btn)

        self.sort_id_btn = QPushButton("按用户ID")
        self.sort_id_btn.setObjectName("sort_btn")
        self.sort_id_btn.setFixedHeight(28)
        self.sort_id_btn.clicked.connect(lambda: self.sort_leaderboard('id'))
        leaderboard_header.addWidget(self.sort_id_btn)

        # 升降序切换按钮
        self.toggle_order_btn = QPushButton("从高到低")
        self.toggle_order_btn.setObjectName("sort_btn_active")
        self.toggle_order_btn.setFixedHeight(28)
        self.toggle_order_btn.clicked.connect(self.toggle_sort_order)
        leaderboard_header.addWidget(self.toggle_order_btn)

        leaderboard_layout.addLayout(leaderboard_header)

        # 排行榜表格
        self.leaderboard_table = QTableWidget()
        self.leaderboard_table.setColumnCount(6)
        self.leaderboard_table.setHorizontalHeaderLabels(["排名", "姓名", "ID", "平均得分", "最高得分", "最低得分"])
        self.leaderboard_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.leaderboard_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.leaderboard_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.leaderboard_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.leaderboard_table.verticalHeader().setVisible(False)
        self.leaderboard_table.setMinimumHeight(250)
        leaderboard_layout.addWidget(self.leaderboard_table)

        right_layout.addWidget(leaderboard_section, 1)

        # 右侧下部：个人信息管理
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

        # 头像和个签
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

        # 个签显示区域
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

        # 按钮行（无注销账户）
        btn_row_layout = QHBoxLayout()
        btn_row_layout.setSpacing(10)
        btn_row_layout.setContentsMargins(0, 0, 0, 0)

        avatar_btn = QPushButton("更换头像")
        avatar_btn.setObjectName("secondary_btn")
        avatar_btn.setFixedSize(100, 36)
        avatar_btn.clicked.connect(self.change_avatar)
        btn_row_layout.addWidget(avatar_btn)

        edit_quote_btn = QPushButton("修改个签")
        edit_quote_btn.setObjectName("secondary_btn")
        edit_quote_btn.setFixedSize(100, 36)
        edit_quote_btn.clicked.connect(self.edit_quote)
        btn_row_layout.addWidget(edit_quote_btn)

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
        name_layout.addWidget(self.name_input, 1)
        name_layout.addWidget(save_name_btn)
        profile_layout.addLayout(name_layout)

        # 账号ID
        user_id_label = QLabel(f"账号ID: {self.user_id}")
        user_id_label.setStyleSheet("font-size: 14px; color: #555; padding: 5px 0;")
        profile_layout.addWidget(user_id_label)

        profile_layout.addStretch()

        right_layout.addWidget(profile_section, 1)

        content_layout.addLayout(right_layout, 1)

        main_layout.addLayout(content_layout)

        # 监听用户表格选择变化
        self.user_table.itemSelectionChanged.connect(self.on_user_selection_changed)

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

    def change_avatar(self):
        """更换头像"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择头像图片", "",
            "图片文件 (*.png *.jpg *.jpeg *.bmp *.gif)"
        )

        if file_path:
            crop_dialog = AvatarCropDialog(file_path, self)
            crop_dialog.avatar_selected.connect(self.on_avatar_cropped)
            crop_dialog.exec()

    def on_avatar_cropped(self, cropped_pixmap):
        """头像裁剪完成"""
        app_avatar_dir = os.path.join(os.getcwd(), "avatars")
        if not os.path.exists(app_avatar_dir):
            os.makedirs(app_avatar_dir)

        new_path = os.path.join(app_avatar_dir, f"{self.user_id}_avatar.png")
        cropped_pixmap.save(new_path)

        if self.db_manager:
            self.db_manager.update_user_avatar(self.user_id, new_path)
            self.user_info['avatar_path'] = new_path

        if self.main_window:
            self.main_window.update_user_info(self.user_info)

        self.update_avatar_preview()
        CustomMessageBox.information(self, "成功", "头像已更新！")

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

    def update_quote_display(self):
        """更新个签显示"""
        quote = "加油！坚持下去就是胜利！"
        if self.db_manager:
            db_quote = self.db_manager.get_user_quote(self.user_id)
            if db_quote:
                quote = db_quote

        self.quote_label.setText(quote)
        self.quote_label_main.setText(quote)

    def edit_quote(self):
        """修改个签"""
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
        current_quote = self.quote_label.text().strip()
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

    def save_name(self):
        new_name = self.name_input.text().strip()
        if not new_name:
            CustomMessageBox.warning(self, "提示", "请输入姓名")
            return

        if new_name == self.user_info.get('name'):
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
                CustomMessageBox.warning(self, "错误", "该名字已被使用，请更换")
        else:
            self.user_info['name'] = new_name

    def load_data(self):
        if not self.db_manager:
            return

        self.load_admin_stats()
        self.load_users_data()
        self.load_leaderboard()
        self.update_quote_display()

    def load_admin_stats(self):
        if not self.db_manager:
            return

        stats = self.db_manager.get_admin_stats()

        self.update_stat_card(self.user_count_card, str(stats['total_users']))
        self.update_stat_card(self.total_training_card, str(stats['total_trainings']))
        self.update_stat_card(self.max_training_card, str(stats['max_training_count']))
        self.update_stat_card(self.highest_avg_card, f"{stats['highest_avg_score']:.1f}")
        self.update_stat_card(self.lowest_avg_card, f"{stats['lowest_avg_score']:.1f}")
        self.update_stat_card(self.overall_avg_card, f"{stats['overall_avg_score']:.1f}")

    def update_stat_card(self, card, value_text):
        value_label = card.findChild(QLabel, "stat_number")
        if value_label:
            value_label.setText(value_text)

    def load_users_data(self):
        """加载用户列表"""
        if not self.db_manager:
            return

        self.users_data = self.db_manager.get_all_users_with_stats()
        self.user_table.setRowCount(len(self.users_data))

        for row, user in enumerate(self.users_data):
            #设置行高以容纳头像
            self.user_table.setRowHeight(row, 60)

            #增大头像尺寸以更好地填充行
            avatar_label = QLabel()
            avatar_label.setFixedSize(44, 44)
            avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            avatar_path = user.get('avatar_path')
            if avatar_path and os.path.exists(avatar_path):
                pixmap = QPixmap(avatar_path)
            else:
                pixmap = QPixmap(44, 44)
                pixmap.fill(QColor(100, 150, 255))
                painter = QPainter(pixmap)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                path = QPainterPath()
                path.addEllipse(QRectF(0, 0, 44, 44))
                painter.setClipPath(path)
                painter.setPen(Qt.white)
                painter.setFont(QFont("Arial", 18))
                name = user.get('name', 'U')
                painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, name[0].upper() if name else 'U')
                painter.end()
            # 圆形头像
            rounded = QPixmap(44, 44)
            rounded.fill(QColor(0, 0, 0, 0))
            p = QPainter(rounded)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            clip_path = QPainterPath()
            clip_path.addEllipse(QRectF(0, 0, 44, 44))
            p.setClipPath(clip_path)
            p.drawPixmap(0, 0, pixmap.scaled(44, 44, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
            p.end()
            avatar_label.setPixmap(rounded)
            # 用居中容器包裹头像，使其在单元格中水平+垂直居中
            avatar_container = QWidget()
            avatar_layout = QHBoxLayout(avatar_container)
            avatar_layout.setContentsMargins(0, 0, 0, 0)
            avatar_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            avatar_layout.addWidget(avatar_label)
            avatar_container.setStyleSheet("background: transparent;")
            self.user_table.setCellWidget(row, 0, avatar_container)

            # 姓名
            name_item = QTableWidgetItem(user.get('name', '未知'))
            name_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.user_table.setItem(row, 1, name_item)

            # ID
            id_item = QTableWidgetItem(user.get('id', 'N/A'))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.user_table.setItem(row, 2, id_item)

            # 总训练次数
            training_item = QTableWidgetItem(str(user.get('total_trainings', 0)))
            training_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.user_table.setItem(row, 3, training_item)

            # 最高得分
            max_item = QTableWidgetItem(f"{user.get('max_score', 0):.1f}")
            max_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.user_table.setItem(row, 4, max_item)

            # 最低得分
            min_item = QTableWidgetItem(f"{user.get('min_score', 0):.1f}")
            min_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.user_table.setItem(row, 5, min_item)

            # 平均得分
            avg_item = QTableWidgetItem(f"{user.get('average_score', 0):.1f}")
            avg_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.user_table.setItem(row, 6, avg_item)

            # 如果被封禁，标记行背景色
            if user.get('is_banned', 0) == 1:
                for col in range(7):
                    item = self.user_table.item(row, col)
                    if item:
                        item.setBackground(QColor(255, 230, 230))
                name_item.setText(f"{user.get('name', '未知')} [已封号]")

    def on_user_selection_changed(self):
        """用户表格选择变化时更新按钮状态"""
        has_selection = len(self.user_table.selectedItems()) > 0
        self.ban_btn.setEnabled(has_selection)
        self.unban_btn.setEnabled(has_selection)
        self.delete_btn.setEnabled(has_selection)

    def get_selected_user_id(self):
        """获取选中的用户ID"""
        selected = self.user_table.selectedItems()
        if not selected:
            return None
        row = selected[0].row()
        id_item = self.user_table.item(row, 2)
        if id_item:
            return id_item.text()
        return None

    def ban_selected_user(self):
        """封号选中用户"""
        user_id = self.get_selected_user_id()
        if not user_id:
            return

        # 获取用户名
        row = self.user_table.currentRow()
        name_item = self.user_table.item(row, 1)
        user_name = name_item.text() if name_item else "未知"

        reply = CustomMessageBox.question(
            self, "确认封号",
            f"确定要封禁用户 {user_name}（ID: {user_id}）吗？\n\n"
            f"封号后该用户将无法修改个人信息，也无法进入主页训练。"
        )

        if reply:
            if self.db_manager:
                success = self.db_manager.ban_user(user_id)
                if success:
                    CustomMessageBox.information(self, "成功", f"用户 {user_name} 已被封禁")
                    self.load_data()
                else:
                    CustomMessageBox.warning(self, "失败", "封号操作失败")
            else:
                CustomMessageBox.warning(self, "错误", "数据库连接失败")

    def unban_selected_user(self):
        """解封选中用户"""
        user_id = self.get_selected_user_id()
        if not user_id:
            return

        row = self.user_table.currentRow()
        name_item = self.user_table.item(row, 1)
        user_name = name_item.text() if name_item else "未知"

        reply = CustomMessageBox.question(
            self, "确认解封",
            f"确定要解封用户 {user_name}（ID: {user_id}）吗？"
        )

        if reply:
            if self.db_manager:
                success = self.db_manager.unban_user(user_id)
                if success:
                    CustomMessageBox.information(self, "成功", f"用户 {user_name} 已解封")
                    self.load_data()
                else:
                    CustomMessageBox.warning(self, "失败", "解封操作失败")
            else:
                CustomMessageBox.warning(self, "错误", "数据库连接失败")

    def delete_selected_user(self):
        """删除选中用户"""
        user_id = self.get_selected_user_id()
        if not user_id:
            return

        row = self.user_table.currentRow()
        name_item = self.user_table.item(row, 1)
        user_name = name_item.text().replace(" [已封号]", "") if name_item else "未知"

        reply = CustomMessageBox.question(
            self, "确认删除",
            f"确定删除此{user_name}用户？\n\n"
            f"该操作将永久删除该用户的所有数据，不可恢复！"
        )

        if reply:
            if self.db_manager:
                success = self.db_manager.delete_user(user_id)
                if success:
                    CustomMessageBox.information(self, "成功", f"用户 {user_name} 已被删除")
                    self.load_data()
                else:
                    CustomMessageBox.warning(self, "失败", "删除用户操作失败")
            else:
                CustomMessageBox.warning(self, "错误", "数据库连接失败")

    def sort_leaderboard(self, sort_type):
        """切换排行榜排序方式"""
        self.current_sort = sort_type

        # 根据排序类型设置默认排序方向
        if sort_type == 'avg_score':
            self.sort_desc = True  # 默认从高到低
        elif sort_type == 'max_score':
            self.sort_desc = True  # 默认从高到低
        elif sort_type == 'min_score':
            self.sort_desc = False  # 默认从低到高
        elif sort_type == 'id':
            self.sort_desc = False  # 按ID从小到大

        # 更新按钮样式
        self.sort_avg_btn.setObjectName("sort_btn_active" if sort_type == 'avg_score' else "sort_btn")
        self.sort_max_btn.setObjectName("sort_btn_active" if sort_type == 'max_score' else "sort_btn")
        self.sort_min_btn.setObjectName("sort_btn_active" if sort_type == 'min_score' else "sort_btn")
        self.sort_id_btn.setObjectName("sort_btn_active" if sort_type == 'id' else "sort_btn")

        # 刷新按钮样式
        for btn in [self.sort_avg_btn, self.sort_max_btn, self.sort_min_btn, self.sort_id_btn]:
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        # 更新切换按钮文字和显示
        if sort_type == 'id':
            self.toggle_order_btn.hide()
        else:
            self.toggle_order_btn.show()
            self.update_toggle_btn_text()

        self.load_leaderboard()

    def update_toggle_btn_text(self):
        """更新升降序切换按钮文字"""
        if self.current_sort == 'min_score':
            # 最低得分：当前是低到高，按钮显示"从高到低"
            self.toggle_order_btn.setText("从高到低" if not self.sort_desc else "从低到高")
        else:
            # 其他得分：当前是高到低，按钮显示"从低到高"
            self.toggle_order_btn.setText("从低到高" if self.sort_desc else "从高到低")

    def toggle_sort_order(self):
        """切换排序方向"""
        self.sort_desc = not self.sort_desc

        if self.current_sort == 'min_score':
            self.toggle_order_btn.setText("从高到低" if not self.sort_desc else "从低到高")
        else:
            self.toggle_order_btn.setText("从低到高" if self.sort_desc else "从高到低")

        self.load_leaderboard()

    def load_leaderboard(self):
        """加载排行榜数据"""
        if not self.db_manager:
            return

        # 获取所有用户数据
        users = self.db_manager.get_all_users_with_stats()

        # 过滤有训练记录的用户
        users_with_scores = [u for u in users if u.get('total_trainings', 0) > 0]

        # 排序
        if self.current_sort == 'avg_score':
            users_with_scores.sort(key=lambda u: u.get('average_score', 0), reverse=self.sort_desc)
        elif self.current_sort == 'max_score':
            users_with_scores.sort(key=lambda u: u.get('max_score', 0), reverse=self.sort_desc)
        elif self.current_sort == 'min_score':
            users_with_scores.sort(key=lambda u: u.get('min_score', 0), reverse=self.sort_desc)
        elif self.current_sort == 'id':
            try:
                users_with_scores.sort(key=lambda u: int(u.get('id', 999)), reverse=self.sort_desc)
            except ValueError:
                users_with_scores.sort(key=lambda u: u.get('id', '999'), reverse=self.sort_desc)

        self.leaderboard_table.setRowCount(len(users_with_scores))

        # 前三名颜色
        rank_colors = [
            QColor(255, 215, 0),    # 金色
            QColor(192, 192, 192),  # 银色
            QColor(205, 127, 50),   # 铜色
        ]

        for row, user in enumerate(users_with_scores):
            # 排名
            rank_item = QTableWidgetItem(str(row + 1))
            rank_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if row < 3:
                rank_item.setBackground(rank_colors[row])
                rank_item.setFont(QFont("Arial", 14, QFont.Weight.Bold))
            self.leaderboard_table.setItem(row, 0, rank_item)

            # 姓名
            name_item = QTableWidgetItem(user.get('name', '未知'))
            name_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.leaderboard_table.setItem(row, 1, name_item)

            # ID
            id_item = QTableWidgetItem(user.get('id', 'N/A'))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.leaderboard_table.setItem(row, 2, id_item)

            # 平均得分
            avg_item = QTableWidgetItem(f"{user.get('average_score', 0):.1f}")
            avg_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.leaderboard_table.setItem(row, 3, avg_item)

            # 最高得分
            max_item = QTableWidgetItem(f"{user.get('max_score', 0):.1f}")
            max_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.leaderboard_table.setItem(row, 4, max_item)

            # 最低得分
            min_item = QTableWidgetItem(f"{user.get('min_score', 0):.1f}")
            min_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.leaderboard_table.setItem(row, 5, min_item)