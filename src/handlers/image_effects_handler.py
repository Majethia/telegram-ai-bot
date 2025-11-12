"""
Image effects handler for upscaling and background removal
"""

import logging
from typing import Optional
from io import BytesIO
import torch
import cv2
import numpy as np
from PIL import Image
from rembg import remove
from src.config import Config

logger = logging.getLogger(__name__)


class ImageEffectsHandler:
    """Handle image upscaling and background removal"""
    
    def __init__(self):
        self.config = Config()
        logger.info("ImageEffectsHandler initialized")
    
    def upscale_image(
        self,
        image: Image.Image,
        scale: int = 2
    ) -> BytesIO:
        """
        Upscale image using OpenCV (lightweight alternative to Real-ESRGAN)
        
        Args:
            image: Input PIL Image
            scale: Upscale factor (2 or 4)
            
        Returns:
            BytesIO object containing upscaled image
        """
        try:
            logger.info(f"Upscaling image by {scale}x")
            
            # Convert PIL to CV2
            img_array = np.array(image.convert('RGB'))
            img_cv2 = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
            
            # Get dimensions
            height, width = img_cv2.shape[:2]
            new_width = width * scale
            new_height = height * scale
            
            # Upscale using LANCZOS interpolation (high quality)
            upscaled = cv2.resize(
                img_cv2,
                (new_width, new_height),
                interpolation=cv2.INTER_LANCZOS4
            )
            
            # Optional: Apply sharpening for better results
            kernel = np.array([[-1,-1,-1],
                             [-1, 9,-1],
                             [-1,-1,-1]])
            upscaled = cv2.filter2D(upscaled, -1, kernel * 0.3)
            
            # Convert back to PIL
            upscaled_rgb = cv2.cvtColor(upscaled, cv2.COLOR_BGR2RGB)
            result_image = Image.fromarray(upscaled_rgb)
            
            # Convert to BytesIO
            bio = BytesIO()
            result_image.save(bio, format='PNG', quality=95)
            bio.seek(0)
            
            logger.info(f"Upscaling complete: {width}x{height} → {new_width}x{new_height}")
            
            return bio
            
        except Exception as e:
            logger.error(f"Error upscaling image: {e}")
            raise
    
    def remove_background(
        self,
        image: Image.Image,
        return_mask: bool = False
    ) -> BytesIO:
        """
        Remove background from image
        
        Args:
            image: Input PIL Image
            return_mask: If True, return mask instead of result
            
        Returns:
            BytesIO object containing image with transparent background
        """
        try:
            logger.info("Removing background from image")
            
            # Resize if too large (for faster processing)
            max_size = 1024
            if max(image.size) > max_size:
                image.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
            
            # Remove background using rembg
            # This uses a pre-trained model (u2net)
            output_image = remove(image)
            
            # Convert to BytesIO
            bio = BytesIO()
            output_image.save(bio, format='PNG')
            bio.seek(0)
            
            logger.info("Background removal complete")
            
            return bio
            
        except Exception as e:
            logger.error(f"Error removing background: {e}")
            raise
    
    def detect_scale_limit(self, image: Image.Image, max_pixels: int = 4096*4096) -> int:
        """
        Determine safe upscale factor based on image size
        
        Args:
            image: Input image
            max_pixels: Maximum allowed pixels after upscaling
            
        Returns:
            Safe scale factor (2 or 4)
        """
        width, height = image.size
        current_pixels = width * height
        
        # Check if 4x would exceed limit
        if current_pixels * 16 > max_pixels:  # 4x4 = 16x pixels
            # Check if 2x is safe
            if current_pixels * 4 > max_pixels:  # 2x2 = 4x pixels
                return 1  # Can't upscale safely
            return 2
        return 4

