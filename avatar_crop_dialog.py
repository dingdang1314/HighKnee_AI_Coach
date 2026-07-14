from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSlider, QScrollArea, QWidget
)
from PySide6.QtCore import Qt, QRectF, Signal, QPointF, QRect
from PySide6.QtGui import QPixmap, QPainter, QImage, QPen, QBrush, QColor, QPainterPath, QFont


class AvatarCropDialog(QDialog):
    """头像裁剪对话框"""

    avatar_selected = Signal(QPixmap)

    def __init__(self, image_path, parent=None):
        super().__init__(parent)
        self.image_path = image_path
        self.scale_factor = 1.0
        self.min_scale = 0.1
        self.max_scale = 3.0
        
        # 拖动相关
        self.is_dragging = False
        self.drag_start_pos = QPointF()
        self.pan_offset = QPointF(0, 0)
        
        # 裁剪区域
        self.crop_size = 280
        self.circle_radius = self.crop_size // 2
        
        self.setWindowTitle("设置头像")
        self.setFixedSize(420, 520)
        self.setModal(True)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        
        self.load_image()
        self.init_ui()

    def load_image(self):
        """加载图片"""
        self.original_pixmap = QPixmap(self.image_path)
        if self.original_pixmap.isNull():
            return

        # 保持原始尺寸，设置初始缩放使图片适应预览区域
        img_w = self.original_pixmap.width()
        img_h = self.original_pixmap.height()
        
        # 计算适应280x280预览框的缩放比例
        fit_scale = min(280 / img_w, 280 / img_h) if img_w > 0 and img_h > 0 else 1.0
        self.current_pixmap = self.original_pixmap
        self.scale_factor = fit_scale  # 初始缩放到适应预览框
        self.pan_offset = QPointF(0, 0)

    def init_ui(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #252525;
                border-radius: 12px;
                border: 1px solid #3a3a3a;
            }
            QLabel {
                color: white;
                background-color: transparent;
                font-size: 14px;
            }
            QPushButton {
                background-color: #07c160;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 20px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #06ad56;
            }
            QPushButton#cancel_btn {
                background-color: #4a4a4a;
                color: white;
                border: 1px solid #666;
            }
            QPushButton#cancel_btn:hover {
                background-color: #5a5a5a;
                border-color: #888;
            }
            QSlider::groove:horizontal {
                border: none;
                height: 4px;
                border-radius: 2px;
                background: #3a3a3a;
            }
            QSlider::handle:horizontal {
                background-color: #07c160;
                width: 18px;
                height: 18px;
                margin: -7px 0;
                border-radius: 9px;
            }
            QSlider::add-page:horizontal {
                background-color: #3a3a3a;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background-color: #07c160;
                border-radius: 2px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # 标题栏
        title_layout = QHBoxLayout()
        title_layout.setContentsMargins(10, 8, 10, 8)
        
        cancel_btn_small = QPushButton("取消")
        cancel_btn_small.setObjectName("cancel_btn")
        cancel_btn_small.setFixedSize(80, 36)
        cancel_btn_small.clicked.connect(self.reject)
        
        title = QLabel("设置头像")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: white; background: transparent;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        confirm_btn_small = QPushButton("完成")
        confirm_btn_small.setFixedSize(80, 36)
        confirm_btn_small.clicked.connect(self.confirm)
        
        title_layout.addWidget(cancel_btn_small)
        title_layout.addWidget(title, stretch=1)
        title_layout.addWidget(confirm_btn_small)
        layout.addLayout(title_layout)

        # 分隔线
        divider = QLabel()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: #3a3a3a; margin: 0px;")
        layout.addWidget(divider)

        # 裁剪预览区域 - 直接使用crop_preview无额外背景
        self.crop_preview = CropPreviewWidget(self.crop_size, self)
        self.crop_preview.setFixedSize(self.crop_size, self.crop_size)
        
        # 将预览区域居中
        preview_outer = QHBoxLayout()
        preview_outer.addStretch()
        preview_outer.addWidget(self.crop_preview)
        preview_outer.addStretch()
        layout.addLayout(preview_outer)
        
        # 缩放滑块
        scale_layout = QHBoxLayout()
        scale_layout.addSpacing(30)
        
        self.scale_slider = QSlider(Qt.Orientation.Horizontal)
        self.scale_slider.setMinimum(10)
        self.scale_slider.setMaximum(300)
        self.scale_slider.setValue(100)
        self.scale_slider.setFixedWidth(300)
        self.scale_slider.valueChanged.connect(self.on_scale_changed)
        
        self.scale_value_label = QLabel("100%")
        self.scale_value_label.setStyleSheet("font-size: 13px; color: #999; min-width: 45px;")
        
        scale_layout.addWidget(self.scale_slider)
        scale_layout.addWidget(self.scale_value_label)
        scale_layout.addSpacing(30)
        layout.addLayout(scale_layout)

        # 操作提示
        hint_layout = QHBoxLayout()
        hint_layout.setSpacing(20)
        hint1 = QLabel("拖动图片调整位置")
        hint1.setStyleSheet("color: #666; font-size: 12px;")
        hint2 = QLabel("滑动控制缩放")
        hint2.setStyleSheet("color: #666; font-size: 12px;")
        hint_layout.addWidget(hint1)
        hint_layout.addStretch()
        hint_layout.addWidget(hint2)
        hint_layout.addSpacing(30)
        layout.addLayout(hint_layout)

        layout.addStretch()

        # 初始化预览
        self.update_preview()

    def on_scale_changed(self, value):
        """缩放改变"""
        self.scale_factor = value / 100.0
        self.scale_value_label.setText(f"{value}%")
        self.update_preview()

    def update_preview(self):
        """更新预览"""
        if self.original_pixmap.isNull():
            return
        
        # 计算缩放后的图片
        scaled_width = int(self.original_pixmap.width() * self.scale_factor)
        scaled_height = int(self.original_pixmap.height() * self.scale_factor)
        
        scaled_pixmap = self.original_pixmap.scaled(
            scaled_width, scaled_height,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        
        self.crop_preview.set_image(scaled_pixmap, self.pan_offset)

    def confirm(self):
        """确认裁剪"""
        if self.original_pixmap.isNull():
            self.reject()
            return
        
        # 缩放到目标大小
        final_size = 280  # 头像大小，与裁剪区域一致
        
        # 直接使用裁剪预览的逻辑，从原图裁剪对应区域
        scaled_width = int(self.original_pixmap.width() * self.scale_factor)
        scaled_height = int(self.original_pixmap.height() * self.scale_factor)
        
        # 计算预览区域中圆形裁剪框对应的原图区域
        center = self.crop_size // 2
        radius = center
        
        # 图片在预览中的起始位置
        img_x = center - scaled_width // 2 + self.pan_offset.x()
        img_y = center - scaled_height // 2 + self.pan_offset.y()
        
        # 圆形裁剪区域在图片上的位置
        crop_center_x = center
        crop_center_y = center
        
        # 计算需要从原图裁剪的区域
        src_x = int((crop_center_x - radius) - img_x) / self.scale_factor
        src_y = int((crop_center_y - radius) - img_y) / self.scale_factor
        src_w = int(radius * 2) / self.scale_factor
        src_h = int(radius * 2) / self.scale_factor
        
        # 确保裁剪区域在原图范围内
        src_x = max(0, src_x)
        src_y = max(0, src_y)
        src_w = min(src_w, self.original_pixmap.width() - src_x)
        src_h = min(src_h, self.original_pixmap.height() - src_y)
        
        # 裁剪并生成圆形头像
        result = QPixmap(int(radius * 2), int(radius * 2))
        result.fill(Qt.GlobalColor.transparent)
        
        painter = QPainter(result)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # 圆形裁剪
        path = QPainterPath()
        path.addEllipse(QRectF(0, 0, radius * 2, radius * 2))
        painter.setClipPath(path)
        
        # 从原图裁剪
        cropped = self.original_pixmap.copy(int(src_x), int(src_y), int(src_w), int(src_h))
        scaled_cropped = cropped.scaled(
            int(radius * 2), int(radius * 2),
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        painter.drawPixmap(0, 0, scaled_cropped)
        painter.end()
        
        # 创建最终圆形头像
        final_result = QPixmap(final_size, final_size)
        final_result.fill(Qt.GlobalColor.transparent)
        
        painter2 = QPainter(final_result)
        painter2.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        path2 = QPainterPath()
        path2.addEllipse(QRectF(0, 0, final_size, final_size))
        painter2.setClipPath(path2)
        
        # 缩放result到final_size
        final_scaled = result.scaled(
            final_size, final_size,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        painter2.drawPixmap(0, 0, final_scaled)
        painter2.end()
        
        self.avatar_selected.emit(final_result)
        self.accept()


class CropPreviewWidget(QWidget):
    """裁剪预览组件 - 支持拖动和滚轮缩放"""
    
    def __init__(self, size, parent=None):
        super().__init__(parent)
        self.size = size
        self.setFixedSize(size, size)
        self.image = QPixmap()
        self.offset = QPointF(0, 0)
        self.is_dragging = False
        self.last_pos = QPointF()
        
    def set_image(self, pixmap, offset):
        self.image = pixmap
        self.offset = offset
        self.update()
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # 填充与对话框一致的深色背景
        painter.fillRect(self.rect(), QColor(37, 37, 37))
        
        if self.image.isNull():
            return
        
        # 创建圆形裁剪路径
        center = self.size // 2
        radius = center
        
        # 绘制灰色遮罩
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(100, 100, 100, 100))
        
        # 外部区域 - 使用 OddEvenFill 代替 ClockwiseFill
        path = QPainterPath()
        path.addRect(0, 0, self.size, self.size)
        path.addEllipse(QRectF(center - radius, center - radius, radius * 2, radius * 2))
        path.setFillRule(Qt.FillRule.OddEvenFill)
        painter.fillPath(path, QColor(0, 0, 0, 120))
        
        # 计算图片位置（居中+偏移）
        img_x = center - self.image.width() // 2 + self.offset.x()
        img_y = center - self.image.height() // 2 + self.offset.y()
        
        # 创建圆形裁剪
        clip_path = QPainterPath()
        clip_path.addEllipse(QRectF(center - radius, center - radius, radius * 2, radius * 2))
        painter.setClipPath(clip_path)
        
        # 绘制图片
        painter.drawPixmap(int(img_x), int(img_y), self.image)
        
        # 绘制圆形边框
        painter.setClipping(False)
        painter.setPen(QPen(QColor(255, 255, 255), 3))
        painter.drawEllipse(QRectF(center - radius, center - radius, radius * 2, radius * 2))
        painter.setPen(QPen(QColor(200, 200, 200), 1))
        painter.drawEllipse(QRectF(center - radius, center - radius, radius * 2, radius * 2))
        
        # 绘制四角方向指示 - 放在圆形裁剪框边缘内侧
        painter.setPen(QPen(QColor(255, 255, 255, 255), 2.5))
        arrow_len = 16
        # 圆形边缘上的位置（稍微向内一点）
        inner_offset = 25
        
        # 上箭头 - 在圆形边缘顶部内侧
        top_y = center - radius + inner_offset
        painter.drawLine(int(center), int(top_y), int(center), int(top_y + arrow_len))
        # 箭头尖端
        painter.drawLine(int(center - 5), int(top_y + arrow_len - 5), int(center), int(top_y + arrow_len))
        painter.drawLine(int(center + 5), int(top_y + arrow_len - 5), int(center), int(top_y + arrow_len))
        # 上方文字 "拖动调整"
        font = QFont()
        font.setPixelSize(11)
        painter.setFont(font)
        painter.drawText(int(center - 25), int(top_y - 5), 50, 15, Qt.AlignmentFlag.AlignCenter, "拖动")
        
        # 下箭头
        bottom_y = center + radius - inner_offset
        painter.drawLine(int(center), int(bottom_y), int(center), int(bottom_y - arrow_len))
        painter.drawLine(int(center - 5), int(bottom_y - arrow_len + 5), int(center), int(bottom_y - arrow_len))
        painter.drawLine(int(center + 5), int(bottom_y - arrow_len + 5), int(center), int(bottom_y - arrow_len))
        
        # 左箭头
        left_x = center - radius + inner_offset
        painter.drawLine(int(left_x), int(center), int(left_x + arrow_len), int(center))
        painter.drawLine(int(left_x + arrow_len - 5), int(center - 5), int(left_x + arrow_len), int(center))
        painter.drawLine(int(left_x + arrow_len - 5), int(center + 5), int(left_x + arrow_len), int(center))
        # 左侧文字 "拖动"
        painter.drawText(int(left_x - 25), int(center - 7), 25, 15, Qt.AlignmentFlag.AlignCenter, "拖")
        
        # 右箭头
        right_x = center + radius - inner_offset
        painter.drawLine(int(right_x), int(center), int(right_x - arrow_len), int(center))
        painter.drawLine(int(right_x - arrow_len + 5), int(center - 5), int(right_x - arrow_len), int(center))
        painter.drawLine(int(right_x - arrow_len + 5), int(center + 5), int(right_x - arrow_len), int(center))
        # 右侧文字
        painter.drawText(int(right_x + 2), int(center - 7), 25, 15, Qt.AlignmentFlag.AlignCenter, "动")
        
    def mousePressEvent(self, event):
        self.is_dragging = True
        self.last_pos = event.position()
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        
    def mouseMoveEvent(self, event):
        if self.is_dragging:
            delta = event.position() - self.last_pos
            self.offset += delta
            self.last_pos = event.position()
            
            # 限制偏移范围
            max_offset = max(self.image.width(), self.image.height()) // 2
            self.offset.setX(max(-max_offset, min(max_offset, self.offset.x())))
            self.offset.setY(max(-max_offset, min(max_offset, self.offset.y())))
            
            self.update()
            # 直接调用父窗口的update_preview方法
            parent = self.parent()
            if parent and hasattr(parent, 'update_preview'):
                parent.update_preview()
            
    def mouseReleaseEvent(self, event):
        self.is_dragging = False
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        
    def enterEvent(self, event):
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        
    def leaveEvent(self, event):
        self.setCursor(Qt.CursorShape.ArrowCursor)
