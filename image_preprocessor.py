import cv2
import numpy as np


class ImagePreprocessor:
    """图像预处理器"""

    def __init__(self, enable_preprocessing=False):
        """
        初始化图像预处理器

        参数:
            enable_preprocessing: 是否启用预处理功能
        """
        self.enable_preprocessing = enable_preprocessing

    def toggle(self, enabled):
        """
        切换预处理功能的启用/禁用状态

        参数:
            enabled: True 启用预处理，False 禁用预处理
        """
        self.enable_preprocessing = enabled

    def process(self, frame):
        """
        处理单帧图像

        参数:
            frame: 输入的BGR图像

        返回:
            处理后的图像
        """
        if not self.enable_preprocessing:
            return frame

        # 可添加去噪、对比度增强等预处理
        enhanced_frame = self.enhance_contrast(frame)

        return enhanced_frame

    def denoise(self, frame):
        """去噪处理"""
        return cv2.fastNlMeansDenoisingColored(frame, None, 10, 10, 7, 21)

    def adjust_brightness(self, frame, alpha=1.0, beta=0):
        """调整亮度和对比度"""
        return cv2.convertScaleAbs(frame, alpha=alpha, beta=beta)

    def enhance_contrast(self, frame):
        """增强对比度"""
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        l = clahe.apply(l)
        lab = cv2.merge((l, a, b))
        return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)