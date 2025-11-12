"""
Test script to validate all modules without requiring credentials
Tests core functionality that doesn't need bot token, MongoDB, or GPU
"""

import sys
import os

# Add project to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def print_header(text):
    print("\n" + "="*60)
    print(f"  {text}")
    print("="*60)

def print_result(test_name, passed):
    symbol = "[PASS]" if passed else "[FAIL]"
    print(f"{symbol} {test_name}")
    return passed

def test_imports():
    """Test that all modules can be imported"""
    print_header("Testing Module Imports")
    
    tests_passed = 0
    tests_total = 0
    
    # Test config (without validation)
    tests_total += 1
    try:
        from src.config import Config
        # Don't validate (needs bot token)
        tests_passed += print_result("Config module", True)
    except Exception as e:
        print_result(f"Config module - {e}", False)
    
    # Test handlers
    handler_modules = [
        ('AI Handler', 'src.handlers.ai_handler', 'AIHandler'),
        ('Image Handler', 'src.handlers.image_handler', 'ImageHandler'),
        ('Document Handler', 'src.handlers.document_handler', 'DocumentHandler'),
        ('Image Effects Handler', 'src.handlers.image_effects_handler', 'ImageEffectsHandler'),
    ]
    
    for name, module_path, class_name in handler_modules:
        tests_total += 1
        try:
            module = __import__(module_path, fromlist=[class_name])
            getattr(module, class_name)
            tests_passed += print_result(f"{name} import", True)
        except Exception as e:
            print_result(f"{name} import - {e}", False)
    
    # Test managers
    manager_modules = [
        ('Load Manager', 'src.managers.load_manager', 'LoadManager'),
        ('Quota Manager', 'src.managers.quota_manager', 'QuotaManager'),
        ('Priority Queue Manager', 'src.managers.priority_queue_manager', 'PriorityQueueManager'),
    ]
    
    for name, module_path, class_name in manager_modules:
        tests_total += 1
        try:
            module = __import__(module_path, fromlist=[class_name])
            getattr(module, class_name)
            tests_passed += print_result(f"{name} import", True)
        except Exception as e:
            print_result(f"{name} import - {e}", False)
    
    # Test utils
    util_modules = [
        ('GPU Detector', 'src.utils.gpu_detector', 'GPUDetector'),
        ('Keyboards', 'src.utils.keyboards', 'Keyboards'),
    ]
    
    for name, module_path, class_name in util_modules:
        tests_total += 1
        try:
            module = __import__(module_path, fromlist=[class_name])
            getattr(module, class_name)
            tests_passed += print_result(f"{name} import", True)
        except Exception as e:
            print_result(f"{name} import - {e}", False)
    
    print(f"\nImport Tests: {tests_passed}/{tests_total} passed")
    return tests_passed == tests_total

def test_gpu_detection():
    """Test GPU detection without needing GPU"""
    print_header("Testing GPU Detection")
    
    tests_passed = 0
    tests_total = 0
    
    try:
        from src.utils.gpu_detector import GPUDetector
        
        detector = GPUDetector()
        
        # Test GPU info retrieval
        tests_total += 1
        gpu_info = detector.get_gpu_info()
        if 'available' in gpu_info and 'device' in gpu_info:
            tests_passed += print_result("GPU info retrieval", True)
        else:
            print_result("GPU info retrieval", False)
        
        # Test capacity calculation
        tests_total += 1
        capacity = detector.calculate_optimal_slots('sd2.1')
        if 'total_slots' in capacity and 'priority_slots' in capacity:
            tests_passed += print_result("Capacity calculation", True)
            print(f"   Auto-detected: {capacity['total_slots']} total slots")
        else:
            print_result("Capacity calculation", False)
        
        # Test model type detection
        tests_total += 1
        model_type = detector.get_model_type_from_name('stabilityai/stable-diffusion-2-1')
        if model_type == 'sd2.1':
            tests_passed += print_result("Model type detection", True)
        else:
            print_result("Model type detection", False)
        
    except Exception as e:
        print_result(f"GPU Detection - {e}", False)
    
    print(f"\nGPU Tests: {tests_passed}/{tests_total} passed")
    return tests_passed == tests_total

def test_quota_manager():
    """Test quota manager without database"""
    print_header("Testing Quota Manager")
    
    tests_passed = 0
    tests_total = 0
    
    try:
        from src.managers.quota_manager import QuotaManager, UserTier
        
        # Initialize without database
        quota = QuotaManager(db_handler=None)
        
        # Test tier info
        tests_total += 1
        tier_info = quota.get_tier_info(UserTier.FREE)
        if 'daily_images' in tier_info and tier_info['daily_images'] == 3:
            tests_passed += print_result("Tier configuration", True)
        else:
            print_result("Tier configuration", False)
        
        # Test all tiers info (returns formatted string)
        tests_total += 1
        all_tiers = quota.get_all_tiers_info()
        if isinstance(all_tiers, str) and 'Free' in all_tiers and 'Standard' in all_tiers:
            tests_passed += print_result("All tiers info", True)
        else:
            print_result("All tiers info", False)
        
        # Test token estimation
        tests_total += 1
        tokens = quota.estimate_tokens("Hello world, how are you?")
        if tokens > 0:
            tests_passed += print_result(f"Token estimation ({tokens} tokens)", True)
        else:
            print_result("Token estimation", False)
        
        # Test tier defaults
        tests_total += 1
        default_tier = quota.get_user_tier(12345)  # Non-existent user
        if default_tier == UserTier.FREE:
            tests_passed += print_result("Default tier (FREE)", True)
        else:
            print_result("Default tier", False)
        
    except Exception as e:
        print_result(f"Quota Manager - {e}", False)
    
    print(f"\nQuota Tests: {tests_passed}/{tests_total} passed")
    return tests_passed == tests_total

def test_document_handler():
    """Test document handler"""
    print_header("Testing Document Handler")
    
    tests_passed = 0
    tests_total = 0
    
    try:
        from src.handlers.document_handler import DocumentHandler
        
        handler = DocumentHandler()
        
        # Test supported formats
        tests_total += 1
        if handler.is_supported("test.pdf"):
            tests_passed += print_result("PDF support detection", True)
        else:
            print_result("PDF support detection", False)
        
        tests_total += 1
        if handler.is_supported("test.docx"):
            tests_passed += print_result("DOCX support detection", True)
        else:
            print_result("DOCX support detection", False)
        
        tests_total += 1
        if not handler.is_supported("test.exe"):
            tests_passed += print_result("Unsupported file detection", True)
        else:
            print_result("Unsupported file detection", False)
        
        # Test text chunking
        tests_total += 1
        long_text = "word " * 1000
        chunks = handler.chunk_text(long_text, chunk_size=100)
        if len(chunks) > 1:
            tests_passed += print_result(f"Text chunking ({len(chunks)} chunks)", True)
        else:
            print_result("Text chunking", False)
        
        # Test summarization
        tests_total += 1
        summary = handler.summarize_text(long_text, max_length=50)
        if len(summary) <= 53:  # 50 + "..."
            tests_passed += print_result("Text summarization", True)
        else:
            print_result("Text summarization", False)
        
    except Exception as e:
        print_result(f"Document Handler - {e}", False)
    
    print(f"\nDocument Tests: {tests_passed}/{tests_total} passed")
    return tests_passed == tests_total

def test_keyboards():
    """Test keyboard layouts"""
    print_header("Testing Keyboard Layouts")
    
    tests_passed = 0
    tests_total = 0
    
    try:
        from src.utils.keyboards import Keyboards
        
        # Test main menu
        tests_total += 1
        main_menu = Keyboards.main_menu()
        if main_menu and hasattr(main_menu, 'inline_keyboard'):
            tests_passed += print_result("Main menu", True)
            print(f"   Buttons: {len(main_menu.inline_keyboard)} rows")
        else:
            print_result("Main menu", False)
        
        # Test upgrade menu
        tests_total += 1
        upgrade_menu = Keyboards.upgrade_tiers()
        if upgrade_menu and hasattr(upgrade_menu, 'inline_keyboard'):
            tests_passed += print_result("Upgrade menu", True)
        else:
            print_result("Upgrade menu", False)
        
        # Test preferences menu
        tests_total += 1
        pref_menu = Keyboards.preferences_menu()
        if pref_menu and hasattr(pref_menu, 'inline_keyboard'):
            tests_passed += print_result("Preferences menu", True)
        else:
            print_result("Preferences menu", False)
        
        # Test image tools menu
        tests_total += 1
        tools_menu = Keyboards.image_tools_menu()
        if tools_menu and hasattr(tools_menu, 'inline_keyboard'):
            tests_passed += print_result("Image tools menu", True)
        else:
            print_result("Image tools menu", False)
        
    except Exception as e:
        print_result(f"Keyboards - {e}", False)
    
    print(f"\nKeyboard Tests: {tests_passed}/{tests_total} passed")
    return tests_passed == tests_total

def test_load_manager():
    """Test load manager"""
    print_header("Testing Load Manager")
    
    tests_passed = 0
    tests_total = 0
    
    try:
        from src.managers.load_manager import LoadManager, RequestType
        
        manager = LoadManager(
            max_concurrent_text=5,
            max_concurrent_image=2,
            max_queue_size=10
        )
        
        # Test queue status
        tests_total += 1
        status = manager.get_queue_status()
        if 'text_queue' in status and 'image_queue' in status:
            tests_passed += print_result("Queue status", True)
        else:
            print_result("Queue status", False)
        
        # Test rate limit check
        tests_total += 1
        allowed, msg = manager.check_rate_limit(12345, RequestType.TEXT_CHAT)
        if allowed:  # First request should be allowed
            tests_passed += print_result("Rate limit check", True)
        else:
            print_result("Rate limit check", False)
        
        # Test user stats
        tests_total += 1
        stats = manager.get_user_stats(12345)
        if 'text_chat' in stats:
            tests_passed += print_result("User statistics", True)
        else:
            print_result("User statistics", False)
        
    except Exception as e:
        print_result(f"Load Manager - {e}", False)
    
    print(f"\nLoad Manager Tests: {tests_passed}/{tests_total} passed")
    return tests_passed == tests_total

def test_image_effects():
    """Test image effects handler"""
    print_header("Testing Image Effects")
    
    tests_passed = 0
    tests_total = 0
    
    try:
        from src.handlers.image_effects_handler import ImageEffectsHandler
        from PIL import Image
        
        handler = ImageEffectsHandler()
        
        # Create test image
        test_image = Image.new('RGB', (100, 100), color='red')
        
        # Test scale limit detection
        tests_total += 1
        scale_limit = handler.detect_scale_limit(test_image)
        if scale_limit in [1, 2, 4]:
            tests_passed += print_result(f"Scale limit detection ({scale_limit}x max)", True)
        else:
            print_result("Scale limit detection", False)
        
    except Exception as e:
        print_result(f"Image Effects - {e}", False)
    
    print(f"\nImage Effects Tests: {tests_passed}/{tests_total} passed")
    return tests_passed == tests_total

def test_priority_queue():
    """Test priority queue manager"""
    print_header("Testing Priority Queue Manager")
    
    tests_passed = 0
    tests_total = 0
    
    try:
        from src.managers.priority_queue_manager import PriorityQueueManager
        from src.managers.quota_manager import QuotaManager
        
        quota = QuotaManager(db_handler=None)
        pqueue = PriorityQueueManager(
            total_slots=6,
            priority_slots=2,
            quota_manager=quota
        )
        
        # Test stats
        tests_total += 1
        stats = pqueue.get_stats()
        if 'priority_available' in stats and 'shared_available' in stats:
            tests_passed += print_result("Queue statistics", True)
            print(f"   Priority slots: {pqueue.priority_slots}")
            print(f"   Total slots: {pqueue.total_slots}")
        else:
            print_result("Queue statistics", False)
        
        # Test status message
        tests_total += 1
        status_msg = pqueue.get_status_message()
        if 'GPU Status' in status_msg:
            tests_passed += print_result("Status message generation", True)
        else:
            print_result("Status message generation", False)
        
    except Exception as e:
        print_result(f"Priority Queue - {e}", False)
    
    print(f"\nPriority Queue Tests: {tests_passed}/{tests_total} passed")
    return tests_passed == tests_total

def main():
    """Run all tests"""
    print("="*60)
    print("  Telegram AI Bot - Module Testing")
    print("  Testing without credentials or external services")
    print("="*60)
    
    results = {}
    
    # Run tests
    results['Imports'] = test_imports()
    results['GPU Detection'] = test_gpu_detection()
    results['Quota Manager'] = test_quota_manager()
    results['Load Manager'] = test_load_manager()
    results['Document Handler'] = test_document_handler()
    results['Image Effects'] = test_image_effects()
    results['Priority Queue'] = test_priority_queue()
    results['Keyboards'] = test_keyboards()
    
    # Summary
    print_header("Test Summary")
    
    total_passed = sum(1 for v in results.values() if v)
    total_tests = len(results)
    
    for test_name, passed in results.items():
        symbol = "[PASS]" if passed else "[FAIL]"
        print(f"{symbol} {test_name}")
    
    print(f"\n{'='*60}")
    print(f"  Overall: {total_passed}/{total_tests} test suites passed")
    print(f"{'='*60}")
    
    if total_passed == total_tests:
        print("\nAll tests passed! Core functionality verified.")
        print("\nYou can test without:")
        print("  - Bot token")
        print("  - MongoDB connection")  
        print("  - GPU (CPU fallback works)")
        print("  - Admin setup")
        print("\nStill needs for full functionality:")
        print("  - Bot token (from @BotFather)")
        print("  - MongoDB (optional, for tier system)")
        print("  - GPU (optional, for faster images)")
        return 0
    else:
        print(f"\n{total_tests - total_passed} test suite(s) failed.")
        print("Check error messages above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())

