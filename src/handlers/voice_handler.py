"""
Voice handler for speech-to-text using Whisper
Processes voice messages and audio files
"""

import logging
from typing import Optional, Dict
from io import BytesIO
import torch
import whisper
from pydub import AudioSegment
from src.config import Config

logger = logging.getLogger(__name__)


class VoiceHandler:
    """Handle voice message transcription using Whisper"""
    
    def __init__(self):
        self.config = Config()
        self.model = None
        self.model_name = self.config.WHISPER_MODEL
        
        logger.info(f"Initializing Voice Handler with model: {self.model_name}")
        self._load_model()
    
    def _load_model(self):
        """Load Whisper model"""
        try:
            logger.info(f"Loading Whisper model: {self.model_name}")
            
            # Load model to GPU if available
            device = "cuda" if self.config.DEVICE == "cuda" and torch.cuda.is_available() else "cpu"
            
            self.model = whisper.load_model(
                self.model_name,
                device=device,
                download_root=self.config.CACHE_DIR
            )
            
            logger.info(f"Whisper model loaded successfully on {device}")
            
        except Exception as e:
            logger.error(f"Error loading Whisper model: {e}")
            raise
    
    def transcribe(
        self,
        audio_bytes: bytes,
        language: Optional[str] = None
    ) -> Dict:
        """
        Transcribe audio to text
        
        Args:
            audio_bytes: Audio file bytes
            language: Language code (e.g., 'en', 'es') or None for auto-detect
            
        Returns:
            Dict with transcription and metadata
        """
        try:
            # Convert to format Whisper can handle
            audio_file = BytesIO(audio_bytes)
            
            # Whisper expects specific formats, convert if needed
            # Most Telegram voice messages are in OGG format
            try:
                audio = AudioSegment.from_file(audio_file)
                # Export as WAV for Whisper
                wav_buffer = BytesIO()
                audio.export(wav_buffer, format="wav")
                wav_buffer.seek(0)
                
                # Save temporarily for Whisper
                import tempfile
                import os
                
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                    temp_file.write(wav_buffer.read())
                    temp_path = temp_file.name
                
                # Transcribe
                logger.info("Transcribing audio...")
                result = self.model.transcribe(
                    temp_path,
                    language=language,
                    fp16=self.config.DEVICE == "cuda"
                )
                
                # Clean up temp file
                os.unlink(temp_path)
                
                return {
                    'success': True,
                    'text': result['text'].strip(),
                    'language': result.get('language', 'unknown'),
                    'duration': audio.duration_seconds,
                    'detected_language': result.get('language'),
                    'segments': len(result.get('segments', []))
                }
                
            except Exception as e:
                logger.error(f"Error converting audio: {e}")
                raise
            
        except Exception as e:
            logger.error(f"Error transcribing audio: {e}")
            return {
                'success': False,
                'error': str(e),
                'text': None
            }
    
    def get_model_info(self) -> Dict:
        """Get information about loaded model"""
        model_info = {
            'tiny': {'params': '39M', 'vram': '~1 GB', 'speed': 'Very Fast'},
            'base': {'params': '74M', 'vram': '~1.5 GB', 'speed': 'Fast'},
            'small': {'params': '244M', 'vram': '~2 GB', 'speed': 'Medium'},
            'medium': {'params': '769M', 'vram': '~5 GB', 'speed': 'Slow'},
            'large': {'params': '1550M', 'vram': '~10 GB', 'speed': 'Very Slow'}
        }
        
        return {
            'model': self.model_name,
            **model_info.get(self.model_name, {'params': 'Unknown', 'vram': 'Unknown', 'speed': 'Unknown'})
        }
    
    def cleanup(self):
        """Free up memory"""
        if self.model is not None:
            del self.model
            self.model = None
        
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

