import logging
from typing import Optional
from io import BytesIO
import torch
from diffusers import StableDiffusionImg2ImgPipeline, StableDiffusionPipeline
from PIL import Image
from src.config import Config

logger = logging.getLogger(__name__)

class ImageHandler:
    """Handler for image-to-image generation using Stable Diffusion"""
    
    def __init__(self):
        self.config = Config()
        self.img2img_pipeline = None
        self.txt2img_pipeline = None
        
        logger.info(f"Initializing Image Handler with model: {self.config.IMAGE_MODEL}")
        self._init_models()
    
    def _init_models(self):
        """Initialize Stable Diffusion models"""
        try:
            # Initialize image-to-image pipeline
            logger.info("Loading image-to-image model...")
            self.img2img_pipeline = StableDiffusionImg2ImgPipeline.from_pretrained(
                self.config.IMAGE_MODEL,
                torch_dtype=torch.float16 if self.config.DEVICE == 'cuda' else torch.float32,
                cache_dir=self.config.CACHE_DIR,
                safety_checker=None,  # Disable safety checker for faster inference
                requires_safety_checker=False
            )
            
            if self.config.DEVICE == 'cuda':
                self.img2img_pipeline = self.img2img_pipeline.to('cuda')
            
            # Enable memory optimizations
            if self.config.DEVICE == 'cuda':
                self.img2img_pipeline.enable_attention_slicing()
                self.img2img_pipeline.enable_vae_slicing()
            
            logger.info("Image-to-image model loaded successfully")
            
            # Initialize text-to-image pipeline (reuses components from img2img)
            logger.info("Loading text-to-image model...")
            self.txt2img_pipeline = StableDiffusionPipeline(
                vae=self.img2img_pipeline.vae,
                text_encoder=self.img2img_pipeline.text_encoder,
                tokenizer=self.img2img_pipeline.tokenizer,
                unet=self.img2img_pipeline.unet,
                scheduler=self.img2img_pipeline.scheduler,
                safety_checker=None,
                feature_extractor=self.img2img_pipeline.feature_extractor,
                requires_safety_checker=False
            )
            
            logger.info("Text-to-image model loaded successfully")
            
        except Exception as e:
            logger.error(f"Error loading models: {e}")
            raise
    
    def generate_from_text(
        self,
        prompt: str,
        negative_prompt: str = "blurry, low quality, distorted",
        num_inference_steps: int = 30,
        guidance_scale: float = 7.5
    ) -> BytesIO:
        """
        Generate image from text prompt
        
        Args:
            prompt: Text description of desired image
            negative_prompt: What to avoid in the image
            num_inference_steps: Number of denoising steps
            guidance_scale: How closely to follow the prompt
            
        Returns:
            BytesIO object containing the generated image
        """
        try:
            logger.info(f"Generating image from prompt: {prompt}")
            
            image = self.txt2img_pipeline(
                prompt=prompt,
                negative_prompt=negative_prompt,
                num_inference_steps=num_inference_steps,
                guidance_scale=guidance_scale
            ).images[0]
            
            # Convert to BytesIO
            bio = BytesIO()
            image.save(bio, format='PNG')
            bio.seek(0)
            
            # Clean up GPU memory after generation
            self._cleanup_memory()
            
            return bio
            
        except Exception as e:
            logger.error(f"Error generating image: {e}")
            self._cleanup_memory()
            raise
    
    def transform_image(
        self,
        image: Image.Image,
        prompt: str,
        negative_prompt: str = "blurry, low quality, distorted",
        strength: float = 0.75,
        num_inference_steps: int = 30,
        guidance_scale: float = 7.5
    ) -> BytesIO:
        """
        Transform an existing image based on a text prompt
        
        Args:
            image: Input PIL Image
            prompt: Text description of desired transformation
            negative_prompt: What to avoid in the image
            strength: How much to transform the image (0-1)
            num_inference_steps: Number of denoising steps
            guidance_scale: How closely to follow the prompt
            
        Returns:
            BytesIO object containing the transformed image
        """
        try:
            logger.info(f"Transforming image with prompt: {prompt}")
            
            # Resize image to optimal size (512x512 for most SD models)
            image = image.convert('RGB')
            image = image.resize((512, 512))
            
            result = self.img2img_pipeline(
                prompt=prompt,
                image=image,
                negative_prompt=negative_prompt,
                strength=strength,
                num_inference_steps=num_inference_steps,
                guidance_scale=guidance_scale
            ).images[0]
            
            # Convert to BytesIO
            bio = BytesIO()
            result.save(bio, format='PNG')
            bio.seek(0)
            
            # Clean up GPU memory after transformation
            self._cleanup_memory()
            
            return bio
            
        except Exception as e:
            logger.error(f"Error transforming image: {e}")
            self._cleanup_memory()
            raise
    
    def _cleanup_memory(self):
        """Clean up GPU memory after operations"""
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.synchronize()
    
    def cleanup(self):
        """Free up all resources and memory"""
        if self.img2img_pipeline is not None:
            del self.img2img_pipeline
        if self.txt2img_pipeline is not None:
            del self.txt2img_pipeline
        
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.synchronize()

