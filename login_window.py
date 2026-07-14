from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QWidget, QGridLayout, QScrollArea, QGraphicsDropShadowEffect
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QColor, QIcon


class CustomMessageBox(QDialog):
    """自定义消息对话框 - 统一风格：白色圆角背景，纯文字，无图标"""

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

        # 纯文字消息，无图标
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


class LoginWindow(QDialog):
    """登录窗口 - 分层浅蓝渐变 + 圆角矩形卡片风格"""

    login_successful = Signal(str, dict, bool)  # 新增第三个参数: is_admin

    def __init__(self, db_manager, parent=None):
        super().__init__(parent)
        self.db_manager = db_manager
        self.setWindowTitle("多动")
        self.setWindowIcon(QIcon("app_icon.png"))
        self.setFixedSize(580, 580)
        self.setModal(True)
        self.init_ui()

    def init_ui(self):
        # ========== 最底层：浅蓝色背景 ==========
        self.setStyleSheet("""
            QDialog {
                background-color: #e8f4fd;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(45, 20, 45, 16)
        main_layout.setSpacing(0)

        # 顶部弹性空间，让卡片居中
        main_layout.addStretch(1)

        # ========== 第二层：过渡色外卡片 ==========
        self.card = QWidget()
        self.card.setObjectName("card")
        self.card.setStyleSheet("""
            QWidget#card {
                background-color: #edf5fb;
                border-radius: 16px;
                border: 1px solid #d8e8f4;
            }
        """)

        # 卡片阴影
        card_shadow = QGraphicsDropShadowEffect(self.card)
        card_shadow.setBlurRadius(25)
        card_shadow.setColor(QColor(0, 0, 0, 25))
        card_shadow.setOffset(0, 3)
        self.card.setGraphicsEffect(card_shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(28, 26, 28, 22)
        card_layout.setSpacing(0)

        # 标题（位于外卡片上，不在内层白色框内）
        title = QLabel("原 地 高 抬 腿 智 能\n教 练 系 统")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("""
            font-size: 30px;
            font-weight: bold;
            color: #2c3e50;
            background-color: transparent;
            line-height: 1.4;
        """)
        card_layout.addWidget(title)

        card_layout.addSpacing(16)

        # ===== 第三层：登录区域白色圆角矩形 =====
        self.login_container = QWidget()
        self.login_container.setObjectName("loginContainer")
        self.login_container.setStyleSheet("""
            QWidget#loginContainer {
                background-color: #ffffff;
                border-radius: 14px;
                border: 1px solid #dce6ef;
            }
        """)

        # 白色框阴影
        login_shadow = QGraphicsDropShadowEffect(self.login_container)
        login_shadow.setBlurRadius(12)
        login_shadow.setColor(QColor(0, 0, 0, 15))
        login_shadow.setOffset(0, 2)
        self.login_container.setGraphicsEffect(login_shadow)

        login_layout = QVBoxLayout(self.login_container)
        login_layout.setContentsMargins(28, 22, 28, 22)
        login_layout.setSpacing(10)

        login_title = QLabel("请输入您的姓名开始训练")
        login_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        login_title.setStyleSheet("""
            font-size: 15px;
            color: #888;
            background-color: transparent;
        """)
        login_layout.addWidget(login_title)

        login_layout.addSpacing(4)

        # 姓名标签
        name_label = QLabel("姓名")
        name_label.setStyleSheet("""
            font-size: 15px;
            color: #555;
            font-weight: bold;
            background-color: transparent;
        """)
        login_layout.addWidget(name_label)

        # 姓名输入
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("请输入您的姓名")
        self.name_input.setMaxLength(20)
        self.name_input.returnPressed.connect(self.do_login)
        self.name_input.setStyleSheet("""
            QLineEdit {
                padding: 12px 16px;
                font-size: 16px;
                border-radius: 10px;
                border: 1px solid #dcdfe6;
                background-color: #fafafa;
                color: #333;
            }
            QLineEdit:focus {
                border: 2px solid #27ae60;
                background-color: white;
            }
        """)
        login_layout.addWidget(self.name_input)

        login_layout.addSpacing(6)

        # 登录按钮
        self.login_btn = QPushButton("开始训练")
        self.login_btn.setObjectName("login_btn")
        self.login_btn.clicked.connect(self.do_login)
        self.login_btn.setStyleSheet("""
            QPushButton#login_btn {
                background-color: #27ae60;
                color: white;
                border-radius: 10px;
                padding: 13px;
                font-size: 16px;
                font-weight: bold;
                border: none;
            }
            QPushButton#login_btn:hover {
                background-color: #229954;
            }
            QPushButton#login_btn:pressed {
                background-color: #1e7e34;
            }
        """)
        login_layout.addWidget(self.login_btn)

        login_layout.addSpacing(4)

        # 切换到选择用户
        self.switch_btn = QPushButton("选择已有用户")
        self.switch_btn.setObjectName("switch_btn")
        self.switch_btn.clicked.connect(self.show_user_list)
        self.switch_btn.setStyleSheet("""
            QPushButton#switch_btn {
                background-color: white;
                color: #555;
                border: 1px solid #dcdfe6;
                border-radius: 10px;
                padding: 11px 20px;
                font-size: 14px;
            }
            QPushButton#switch_btn:hover {
                background-color: #f5f7fa;
                border-color: #c0c4cc;
            }
        """)
        login_layout.addWidget(self.switch_btn)

        card_layout.addWidget(self.login_container)

        # ===== 第三层：用户列表区域浅色圆角矩形（不含返回按钮）=====
        self.user_list_container = QWidget()
        self.user_list_container.setObjectName("userListContainer")
        self.user_list_container.setStyleSheet("""
            QWidget#userListContainer {
                background-color: #f3f8fc;
                border-radius: 14px;
                border: 1px solid #dce6ef;
            }
        """)

        # 用户列表框阴影
        user_list_shadow = QGraphicsDropShadowEffect(self.user_list_container)
        user_list_shadow.setBlurRadius(12)
        user_list_shadow.setColor(QColor(0, 0, 0, 15))
        user_list_shadow.setOffset(0, 2)
        self.user_list_container.setGraphicsEffect(user_list_shadow)

        user_list_layout = QVBoxLayout(self.user_list_container)
        user_list_layout.setContentsMargins(20, 18, 20, 18)
        user_list_layout.setSpacing(10)

        user_list_title = QLabel("选择用户登录")
        user_list_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        user_list_title.setStyleSheet("""
            color: #2c3e50;
            font-size: 17px;
            font-weight: bold;
            padding: 2px 0;
            background-color: transparent;
        """)
        user_list_layout.addWidget(user_list_title)

        # 用户按钮滚动区域
        self.user_buttons_container = QScrollArea()
        self.user_buttons_container.setWidgetResizable(True)
        self.user_buttons_container.setFixedHeight(230)
        self.user_buttons_container.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.user_buttons_container.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: #eef3f8;
                width: 6px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: #c0d0e0;
                border-radius: 3px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover {
                background: #a0b8d0;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        self.user_buttons_widget = QWidget()
        self.user_buttons_widget.setStyleSheet("background-color: transparent;")
        self.user_buttons_layout = QVBoxLayout(self.user_buttons_widget)
        self.user_buttons_layout.setSpacing(8)
        self.user_buttons_layout.setContentsMargins(4, 4, 4, 4)

        self.user_buttons_container.setWidget(self.user_buttons_widget)
        user_list_layout.addWidget(self.user_buttons_container, 1)

        self.user_list_container.hide()

        card_layout.addWidget(self.user_list_container)

        # 返回登录按钮
        card_layout.addSpacing(12)
        self.back_btn = QPushButton("返回登录")
        self.back_btn.setObjectName("back_btn")
        self.back_btn.setStyleSheet("""
            QPushButton#back_btn {
                background-color: #27ae60;
                color: white;
                border-radius: 10px;
                padding: 13px 20px;
                font-size: 15px;
                font-weight: bold;
                border: none;
            }
            QPushButton#back_btn:hover {
                background-color: #229954;
            }
        """)
        self.back_btn.clicked.connect(self.show_login)
        self.back_btn.hide()
        card_layout.addWidget(self.back_btn)

        main_layout.addWidget(self.card)

        # 底部弹性空间，让卡片居中
        main_layout.addStretch(1)

        # 底部提示（卡片外面）
        hint = QLabel("输入姓名即可使用，多人可共享同一设备")
        hint.setStyleSheet("color: rgba(0, 0, 0, 0.35); font-size: 12px; background-color: transparent;")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(hint)

    def show_user_list(self):
        self.login_container.hide()
        self.user_list_container.show()
        self.back_btn.show()

        # 清空现有按钮
        while self.user_buttons_layout.count():
            item = self.user_buttons_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        users = self.db_manager.get_user_list(exclude_admin=True) if self.db_manager else []

        if not users:
            no_user_label = QLabel("暂无历史用户\n请直接输入姓名创建新用户")
            no_user_label.setStyleSheet("color: #999; font-size: 14px; padding: 30px; background-color: transparent;")
            no_user_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.user_buttons_layout.addWidget(no_user_label)
        else:
            for user in users:
                # 第四层：每个用户账号白色小圆角矩形
                user_card = QWidget()
                user_card.setObjectName("userCard")
                user_card.setStyleSheet("""
                    QWidget#userCard {
                        background-color: #ffffff;
                        border-radius: 10px;
                        border: 1px solid #dce6ef;
                    }
                    QWidget#userCard:hover {
                        background-color: #f7fbfe;
                        border: 1px solid #b8d4e8;
                    }
                """)

                card_layout = QVBoxLayout(user_card)
                card_layout.setContentsMargins(16, 10, 16, 10)
                card_layout.setSpacing(2)

                name_label = QLabel(user.get('name', '未知'))
                name_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
                name_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #2c3e50; background-color: transparent;")

                id_label = QLabel(f"账号: {user.get('id', 'N/A')}")
                id_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
                id_label.setStyleSheet("font-size: 12px; color: #999; background-color: transparent;")

                card_layout.addWidget(name_label)
                card_layout.addWidget(id_label)

                # 点击事件
                user_card.mousePressEvent = lambda e, u=user: self.login_as_user(u)
                self.user_buttons_layout.addWidget(user_card)

        self.user_buttons_layout.addStretch()

    def show_login(self):
        self.user_list_container.hide()
        self.back_btn.hide()
        self.login_container.show()
        self.name_input.clear()

    def reset(self):
        """重置登录窗口状态"""
        self.name_input.clear()
        self.login_container.show()
        self.user_list_container.hide()
        self.back_btn.hide()
        while self.user_buttons_layout.count() > 1:
            item = self.user_buttons_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def login_as_user(self, user):
        user_id = user['id']
        user_info = self.db_manager.get_user(user_id) if self.db_manager else user
        is_admin = (user_id == '000')
        if self.db_manager and self.db_manager.is_user_banned(user_id):
            is_admin = False
            CustomMessageBox.information(self, "提示", "您的账号已被封禁，部分功能受限")
        self.login_successful.emit(user_id, user_info, is_admin)
        self.accept()

    def do_login(self):
        name = self.name_input.text().strip()

        if not name:
            CustomMessageBox.warning(self, "提示", "请输入您的姓名")
            return

        if len(name) > 20:
            CustomMessageBox.warning(self, "提示", "姓名不能超过20个字符")
            return

        is_admin = (name == "灰太狼")

        if self.db_manager:
            # 检查姓名是否已存在
            if self.db_manager.check_name_exists(name, exclude_user_id=None):
                CustomMessageBox.warning(self, "提示", "该用户已存在，请选择已有用户登录")
                return

            if is_admin:
                user_id = self.db_manager.create_user(name, is_admin=True)
                if user_id:
                    user_info = self.db_manager.get_user(user_id)
                    CustomMessageBox.information(self, "欢迎", f"欢迎管理员 {name}！\n管理员ID: {user_id}")
                    self.login_successful.emit(user_id, user_info, True)
                    self.accept()
                else:
                    CustomMessageBox.warning(self, "错误", "管理员登录失败，请重试")
            else:
                user_id = self.db_manager.create_user(name, is_admin=False)
                if user_id:
                    user_info = self.db_manager.get_user(user_id)
                    CustomMessageBox.information(self, "欢迎", f"欢迎 {name}！\n您的账号: {user_id}")
                    self.login_successful.emit(user_id, user_info, False)
                    self.accept()
                else:
                    CustomMessageBox.warning(self, "注册失败", "当前名字已被占用")
        else:
            CustomMessageBox.warning(self, "提示", "数据库未连接，将以访客模式继续")
            self.login_successful.emit("GUEST", {'id': 'GUEST', 'name': name}, False)
            self.accept()

    def closeEvent(self, event):
        """关闭按钮直接退出程序"""
        import sys
        sys.exit(0)
