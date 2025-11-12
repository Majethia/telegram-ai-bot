"""
GPU detection and automatic capacity calculation
Detects GPU VRAM and calculates optimal concurrent operations
"""

import logging
import torch

logger = logging.getLogger(__name__)


class GPUDetector:
    """Detect GPU capabilities and calculate optimal settings"""
    
    def __init__(self):
        self.has_gpu = torch.cuda.is_available()
        self.device_name = None
        self.total_vram_gb = 0
        self.available_vram_gb = 0
        self.device_count = 0
        
        if self.has_gpu:
            self._detect_gpu()
    
    def _detect_gpu(self):
        """Detect GPU specifications"""
        try:
            self.device_count = torch.cuda.device_count()
            
            # Get first GPU info (can extend for multi-GPU later)
            self.device_name = torch.cuda.get_device_name(0)
            
            # Get VRAM in GB
            props = torch.cuda.get_device_properties(0)
            self.total_vram_gb = props.total_memory / (1024**3)
            
            # Get currently available VRAM
            torch.cuda.empty_cache()
            self.available_vram_gb = torch.cuda.mem_get_info()[0] / (1024**3)
            
            logger.info(f"GPU Detected: {self.device_name}")
            logger.info(f"Total VRAM: {self.total_vram_gb:.1f} GB")
            logger.info(f"Available VRAM: {self.available_vram_gb:.1f} GB")
            
        except Exception as e:
            logger.error(f"Error detecting GPU: {e}")
    
    def calculate_optimal_slots(self, model_type: str = "sd2.1") -> dict:
        """
        Calculate optimal concurrent image operations based on VRAM
        
        Args:
            model_type: Type of model being used
            
        Returns:
            dict with total_slots and priority_slots
        """
        if not self.has_gpu:
            logger.info("No GPU detected, using CPU settings")
            return {
                'total_slots': 1,
                'priority_slots': 0,
                'reason': 'CPU mode - sequential processing'
            }
        
        # Estimated VRAM requirements per concurrent operation
        vram_requirements = {
            'sd1.5': 3.5,      # Stable Diffusion 1.5 in FP16
            'sd2.1': 5.0,      # Stable Diffusion 2.1 in FP16
            'sdxl': 10.0,      # SDXL in FP16
            'default': 5.0
        }
        
        vram_per_operation = vram_requirements.get(model_type, vram_requirements['default'])
        
        # Reserve 2GB for system and text model
        reserved_vram = 2.0
        available_for_images = max(0, self.total_vram_gb - reserved_vram)
        
        # Calculate how many concurrent operations fit
        max_operations = int(available_for_images / vram_per_operation)
        
        # Clamp between 1 and 16 (reasonable limits)
        max_operations = max(1, min(max_operations, 16))
        
        # Priority slots = ~30% of total (rounded)
        priority_slots = max(1, int(max_operations * 0.3))
        
        result = {
            'total_slots': max_operations,
            'priority_slots': priority_slots,
            'shared_slots': max_operations - priority_slots,
            'vram_total': self.total_vram_gb,
            'vram_available': self.available_vram_gb,
            'vram_per_operation': vram_per_operation,
            'gpu_name': self.device_name,
            'reason': f'Auto-calculated based on {self.total_vram_gb:.1f}GB VRAM'
        }
        
        logger.info(
            f"Auto-calculated GPU capacity: {result['total_slots']} total slots "
            f"({result['priority_slots']} priority, {result['shared_slots']} shared)"
        )
        
        return result
    
    def get_model_type_from_name(self, model_name: str) -> str:
        """Determine model type from model name"""
        model_name_lower = model_name.lower()
        
        if 'xl' in model_name_lower or 'sdxl' in model_name_lower:
            return 'sdxl'
        elif '2-1' in model_name_lower or '2.1' in model_name_lower or 'v2' in model_name_lower:
            return 'sd2.1'
        elif '1-5' in model_name_lower or '1.5' in model_name_lower or 'v1' in model_name_lower:
            return 'sd1.5'
        else:
            return 'default'
    
    def get_gpu_info(self) -> dict:
        """Get comprehensive GPU information"""
        if not self.has_gpu:
            return {
                'available': False,
                'device': 'CPU',
                'count': 0,
                'vram_gb': 0,
                'recommendation': 'CPU mode - slow but functional'
            }
        
        return {
            'available': True,
            'device': self.device_name,
            'count': self.device_count,
            'vram_total_gb': round(self.total_vram_gb, 1),
            'vram_available_gb': round(self.available_vram_gb, 1),
            'cuda_version': torch.version.cuda,
            'recommendation': self._get_recommendation()
        }
    
    def _get_recommendation(self) -> str:
        """Get recommendation based on VRAM"""
        if self.total_vram_gb >= 24:
            return "Excellent - Can run SDXL and high concurrency"
        elif self.total_vram_gb >= 12:
            return "Good - Can run SD 2.1 with multiple concurrent operations"
        elif self.total_vram_gb >= 8:
            return "Adequate - Recommended SD 2.1 or SD 1.5"
        elif self.total_vram_gb >= 6:
            return "Limited - Recommend SD 1.5, reduce concurrent operations"
        else:
            return "Very Limited - Consider CPU mode or cloud GPU"

