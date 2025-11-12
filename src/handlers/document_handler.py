"""
Document handler for processing various file types
Supports PDF, TXT, DOCX, and more
"""

import logging
from typing import Optional, Dict, Any
from io import BytesIO
import PyPDF2
from docx import Document as DocxDocument

logger = logging.getLogger(__name__)


class DocumentHandler:
    """Handle document processing and text extraction"""
    
    def __init__(self):
        logger.info("DocumentHandler initialized")
        self.supported_extensions = {
            '.pdf': self._extract_pdf,
            '.txt': self._extract_txt,
            '.docx': self._extract_docx,
            '.doc': self._extract_docx,
        }
    
    def is_supported(self, filename: str) -> bool:
        """Check if file type is supported"""
        ext = self._get_extension(filename)
        return ext in self.supported_extensions
    
    def _get_extension(self, filename: str) -> str:
        """Get file extension in lowercase"""
        return '.' + filename.lower().split('.')[-1] if '.' in filename else ''
    
    def extract_text(self, file_bytes: bytes, filename: str) -> Dict[str, Any]:
        """
        Extract text from document
        
        Args:
            file_bytes: File content as bytes
            filename: Original filename
            
        Returns:
            Dict with text, metadata, and status
        """
        ext = self._get_extension(filename)
        
        if ext not in self.supported_extensions:
            return {
                'success': False,
                'error': f'Unsupported file type: {ext}',
                'text': None,
                'metadata': {}
            }
        
        try:
            extractor = self.supported_extensions[ext]
            text, metadata = extractor(file_bytes)
            
            return {
                'success': True,
                'text': text,
                'metadata': metadata,
                'char_count': len(text),
                'word_count': len(text.split()),
                'filename': filename
            }
            
        except Exception as e:
            logger.error(f"Error extracting text from {filename}: {e}")
            return {
                'success': False,
                'error': str(e),
                'text': None,
                'metadata': {}
            }
    
    def _extract_pdf(self, file_bytes: bytes) -> tuple[str, Dict]:
        """Extract text from PDF"""
        pdf_file = BytesIO(file_bytes)
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        
        text_parts = []
        for page_num, page in enumerate(pdf_reader.pages):
            text_parts.append(page.extract_text())
        
        full_text = '\n\n'.join(text_parts)
        
        metadata = {
            'pages': len(pdf_reader.pages),
            'format': 'PDF'
        }
        
        # Try to get PDF metadata
        if pdf_reader.metadata:
            if pdf_reader.metadata.title:
                metadata['title'] = pdf_reader.metadata.title
            if pdf_reader.metadata.author:
                metadata['author'] = pdf_reader.metadata.author
        
        return full_text, metadata
    
    def _extract_txt(self, file_bytes: bytes) -> tuple[str, Dict]:
        """Extract text from TXT file"""
        # Try different encodings
        encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
        
        for encoding in encodings:
            try:
                text = file_bytes.decode(encoding)
                metadata = {
                    'format': 'TXT',
                    'encoding': encoding
                }
                return text, metadata
            except UnicodeDecodeError:
                continue
        
        # If all fail, use utf-8 with error handling
        text = file_bytes.decode('utf-8', errors='replace')
        metadata = {
            'format': 'TXT',
            'encoding': 'utf-8 (with errors)'
        }
        return text, metadata
    
    def _extract_docx(self, file_bytes: bytes) -> tuple[str, Dict]:
        """Extract text from DOCX file"""
        doc_file = BytesIO(file_bytes)
        doc = DocxDocument(doc_file)
        
        # Extract paragraphs
        text_parts = [para.text for para in doc.paragraphs if para.text.strip()]
        full_text = '\n\n'.join(text_parts)
        
        metadata = {
            'paragraphs': len(doc.paragraphs),
            'format': 'DOCX'
        }
        
        # Try to get core properties
        try:
            if doc.core_properties.title:
                metadata['title'] = doc.core_properties.title
            if doc.core_properties.author:
                metadata['author'] = doc.core_properties.author
        except:
            pass
        
        return full_text, metadata
    
    def summarize_text(self, text: str, max_length: int = 500) -> str:
        """
        Create a simple summary of text
        For AI summarization, pass to AI handler
        """
        if len(text) <= max_length:
            return text
        
        # Simple truncation with ellipsis
        return text[:max_length] + "..."
    
    def chunk_text(self, text: str, chunk_size: int = 2000) -> list[str]:
        """
        Split text into chunks for processing
        Useful for long documents that exceed token limits
        """
        chunks = []
        words = text.split()
        current_chunk = []
        current_length = 0
        
        for word in words:
            word_length = len(word) + 1  # +1 for space
            
            if current_length + word_length > chunk_size and current_chunk:
                chunks.append(' '.join(current_chunk))
                current_chunk = [word]
                current_length = word_length
            else:
                current_chunk.append(word)
                current_length += word_length
        
        if current_chunk:
            chunks.append(' '.join(current_chunk))
        
        return chunks
    
    def get_supported_formats(self) -> str:
        """Get list of supported formats"""
        formats = list(self.supported_extensions.keys())
        return ", ".join(formats)

