import logging
from typing import Optional
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
import requests
from src.config import Config

logger = logging.getLogger(__name__)

class AIHandler:
    """Handler for AI text generation"""
    
    def __init__(self):
        self.config = Config()
        self.backend = self.config.AI_BACKEND
        self.model = None
        self.tokenizer = None
        self.pipeline = None
        
        logger.info(f"Initializing AI Handler with backend: {self.backend}")
        
        if self.backend == 'transformers':
            self._init_transformers()
        elif self.backend == 'ollama':
            self._init_ollama()
        else:
            raise ValueError(f"Unknown AI backend: {self.backend}")
    
    def _init_transformers(self):
        """Initialize transformers-based model"""
        try:
            logger.info(f"Loading model: {self.config.TEXT_MODEL}")
            
            self.tokenizer = AutoTokenizer.from_pretrained(
                self.config.TEXT_MODEL,
                cache_dir=self.config.CACHE_DIR
            )
            
            self.model = AutoModelForCausalLM.from_pretrained(
                self.config.TEXT_MODEL,
                cache_dir=self.config.CACHE_DIR,
                torch_dtype=torch.float16 if self.config.DEVICE == 'cuda' else torch.float32,
                low_cpu_mem_usage=True
            )
            
            if self.config.DEVICE == 'cuda':
                self.model = self.model.to('cuda')
            
            logger.info("Model loaded successfully")
            
        except Exception as e:
            logger.error(f"Error loading model: {e}")
            raise
    
    def _init_ollama(self):
        """Initialize Ollama backend"""
        try:
            # Test connection to Ollama
            response = requests.get(f"{self.config.OLLAMA_URL}/api/tags")
            if response.status_code == 200:
                logger.info("Connected to Ollama successfully")
            else:
                raise ConnectionError("Failed to connect to Ollama")
        except Exception as e:
            logger.error(f"Error connecting to Ollama: {e}")
            raise
    
    def generate_response(self, prompt: str, max_length: int = 150) -> str:
        """
        Generate AI response based on the prompt
        
        Args:
            prompt: Input text prompt
            max_length: Maximum length of generated response
            
        Returns:
            Generated response text
        """
        try:
            if self.backend == 'transformers':
                return self._generate_transformers(prompt, max_length)
            elif self.backend == 'ollama':
                return self._generate_ollama(prompt)
        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return f"Sorry, I encountered an error: {str(e)}"
    
    def _generate_transformers(self, prompt: str, max_length: int) -> str:
        """Generate response using transformers"""
        inputs = self.tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512)
        
        if self.config.DEVICE == 'cuda':
            inputs = {k: v.to('cuda') for k, v in inputs.items()}
        
        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=max_length,
                do_sample=True,
                temperature=0.7,
                top_p=0.9,
                pad_token_id=self.tokenizer.eos_token_id
            )
        
        response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
        
        # Remove the prompt from the response
        if response.startswith(prompt):
            response = response[len(prompt):].strip()
        
        return response if response else "I'm not sure how to respond to that."
    
    def _generate_ollama(self, prompt: str) -> str:
        """Generate response using Ollama"""
        try:
            response = requests.post(
                f"{self.config.OLLAMA_URL}/api/generate",
                json={
                    "model": self.config.OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json().get('response', 'No response generated')
            else:
                return f"Error from Ollama: {response.status_code}"
                
        except Exception as e:
            logger.error(f"Error calling Ollama: {e}")
            return f"Error connecting to Ollama: {str(e)}"

