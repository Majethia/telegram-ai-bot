"""
Database handler for MongoDB
Manages user data, preferences, and usage statistics
"""

import logging
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import ConnectionFailure, DuplicateKeyError
from src.config import Config

logger = logging.getLogger(__name__)


class DatabaseHandler:
    """Handle all database operations for the Telegram bot"""
    
    def __init__(self):
        self.config = Config()
        self.client = None
        self.db = None
        self.users = None
        self.conversations = None
        self.generations = None
        
        self._connect()
        self._setup_collections()
    
    def _connect(self):
        """Connect to MongoDB"""
        try:
            self.client = MongoClient(
                self.config.MONGODB_URI,
                serverSelectionTimeoutMS=5000
            )
            # Test connection
            self.client.admin.command('ping')
            
            self.db = self.client[self.config.MONGODB_DATABASE]
            logger.info(f"Connected to MongoDB database: {self.config.MONGODB_DATABASE}")
            
        except ConnectionFailure as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            raise
    
    def _setup_collections(self):
        """Set up collections and indexes"""
        # Users collection
        self.users = self.db.users
        self.users.create_index("user_id", unique=True)
        self.users.create_index("username")
        self.users.create_index("created_at")
        
        # Conversations collection (for context/history)
        self.conversations = self.db.conversations
        self.conversations.create_index([("user_id", ASCENDING), ("timestamp", DESCENDING)])
        self.conversations.create_index("timestamp", expireAfterSeconds=86400*30)  # 30 days TTL
        
        # Generations collection (image generation history)
        self.generations = self.db.generations
        self.generations.create_index([("user_id", ASCENDING), ("timestamp", DESCENDING)])
        self.generations.create_index("timestamp")
        self.generations.create_index("generation_type")
        
        logger.info("Database collections and indexes created")
    
    # ==================== USER MANAGEMENT ====================
    
    def create_user(self, user_id: int, username: str = None, first_name: str = None, 
                   last_name: str = None) -> Dict[str, Any]:
        """
        Create a new user in the database
        
        Args:
            user_id: Telegram user ID
            username: Telegram username
            first_name: User's first name
            last_name: User's last name
            
        Returns:
            User document
        """
        user_doc = {
            "user_id": user_id,
            "username": username,
            "first_name": first_name,
            "last_name": last_name,
            "created_at": datetime.utcnow(),
            "last_active": datetime.utcnow(),
            "preferences": self._default_preferences(),
            "statistics": self._default_statistics(),
            "is_active": True,
            "is_banned": False
        }
        
        try:
            self.users.insert_one(user_doc)
            logger.info(f"Created new user: {user_id} (@{username})")
            return user_doc
        except DuplicateKeyError:
            logger.warning(f"User {user_id} already exists")
            return self.get_user(user_id)
    
    def get_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Get user by ID"""
        return self.users.find_one({"user_id": user_id})
    
    def update_user(self, user_id: int, updates: Dict[str, Any]) -> bool:
        """
        Update user fields
        
        Args:
            user_id: Telegram user ID
            updates: Dictionary of fields to update
            
        Returns:
            True if successful
        """
        updates["last_active"] = datetime.utcnow()
        result = self.users.update_one(
            {"user_id": user_id},
            {"$set": updates}
        )
        return result.modified_count > 0
    
    def get_or_create_user(self, user_id: int, username: str = None, 
                          first_name: str = None, last_name: str = None) -> Dict[str, Any]:
        """Get user or create if doesn't exist"""
        user = self.get_user(user_id)
        if not user:
            user = self.create_user(user_id, username, first_name, last_name)
        else:
            # Update last active
            self.update_user(user_id, {"last_active": datetime.utcnow()})
        return user
    
    def get_all_users(self, active_only: bool = True) -> List[Dict[str, Any]]:
        """Get all users"""
        query = {"is_active": True} if active_only else {}
        return list(self.users.find(query))
    
    def get_user_count(self, active_only: bool = True) -> int:
        """Get total user count"""
        query = {"is_active": True} if active_only else {}
        return self.users.count_documents(query)
    
    # ==================== PREFERENCES ====================
    
    def _default_preferences(self) -> Dict[str, Any]:
        """Default user preferences"""
        return {
            "language": "en",
            "ai_model": "default",
            "image_model": "default",
            "image_steps": 30,
            "image_guidance": 7.5,
            "negative_prompt": "blurry, low quality, distorted",
            "context_length": 5,
            "notifications": True,
            "custom_settings": {}
        }
    
    def get_preferences(self, user_id: int) -> Dict[str, Any]:
        """Get user preferences"""
        user = self.get_user(user_id)
        if user:
            return user.get("preferences", self._default_preferences())
        return self._default_preferences()
    
    def update_preferences(self, user_id: int, preferences: Dict[str, Any]) -> bool:
        """
        Update user preferences
        
        Args:
            user_id: Telegram user ID
            preferences: Dictionary of preference updates
            
        Returns:
            True if successful
        """
        # Build update dict with proper MongoDB syntax
        update_dict = {f"preferences.{key}": value for key, value in preferences.items()}
        
        result = self.users.update_one(
            {"user_id": user_id},
            {"$set": update_dict}
        )
        
        if result.modified_count > 0:
            logger.info(f"Updated preferences for user {user_id}")
            return True
        return False
    
    def get_preference(self, user_id: int, key: str, default: Any = None) -> Any:
        """Get a specific preference value"""
        prefs = self.get_preferences(user_id)
        return prefs.get(key, default)
    
    def set_preference(self, user_id: int, key: str, value: Any) -> bool:
        """Set a specific preference value"""
        return self.update_preferences(user_id, {key: value})
    
    # ==================== STATISTICS ====================
    
    def _default_statistics(self) -> Dict[str, Any]:
        """Default user statistics"""
        return {
            "total_messages": 0,
            "total_images_generated": 0,
            "total_images_transformed": 0,
            "total_errors": 0,
            "first_message": None,
            "last_message": None
        }
    
    def increment_stat(self, user_id: int, stat_name: str, amount: int = 1) -> bool:
        """Increment a user statistic"""
        result = self.users.update_one(
            {"user_id": user_id},
            {"$inc": {f"statistics.{stat_name}": amount}}
        )
        return result.modified_count > 0
    
    def get_statistics(self, user_id: int) -> Dict[str, Any]:
        """Get user statistics"""
        user = self.get_user(user_id)
        if user:
            return user.get("statistics", self._default_statistics())
        return self._default_statistics()
    
    def update_message_timestamp(self, user_id: int):
        """Update first/last message timestamps"""
        now = datetime.utcnow()
        user = self.get_user(user_id)
        
        updates = {"statistics.last_message": now}
        if not user or not user.get("statistics", {}).get("first_message"):
            updates["statistics.first_message"] = now
        
        self.users.update_one(
            {"user_id": user_id},
            {"$set": updates}
        )
    
    # ==================== CONVERSATION HISTORY ====================
    
    def save_message(self, user_id: int, role: str, content: str, 
                    metadata: Dict[str, Any] = None) -> str:
        """
        Save a conversation message
        
        Args:
            user_id: Telegram user ID
            role: 'user' or 'assistant'
            content: Message content
            metadata: Additional metadata
            
        Returns:
            Message ID
        """
        message_doc = {
            "user_id": user_id,
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow(),
            "metadata": metadata or {}
        }
        
        result = self.conversations.insert_one(message_doc)
        return str(result.inserted_id)
    
    def get_conversation_history(self, user_id: int, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent conversation history"""
        messages = self.conversations.find(
            {"user_id": user_id}
        ).sort("timestamp", DESCENDING).limit(limit)
        
        return list(reversed(list(messages)))
    
    def clear_conversation_history(self, user_id: int) -> int:
        """Clear conversation history for user"""
        result = self.conversations.delete_many({"user_id": user_id})
        return result.deleted_count
    
    # ==================== IMAGE GENERATION HISTORY ====================
    
    def save_generation(self, user_id: int, generation_type: str, prompt: str,
                       success: bool = True, metadata: Dict[str, Any] = None) -> str:
        """
        Save image generation record
        
        Args:
            user_id: Telegram user ID
            generation_type: 'text_to_image' or 'image_to_image'
            prompt: Generation prompt
            success: Whether generation succeeded
            metadata: Additional metadata
            
        Returns:
            Generation ID
        """
        gen_doc = {
            "user_id": user_id,
            "generation_type": generation_type,
            "prompt": prompt,
            "success": success,
            "timestamp": datetime.utcnow(),
            "metadata": metadata or {}
        }
        
        result = self.generations.insert_one(gen_doc)
        
        # Update user statistics
        if success:
            if generation_type == "text_to_image":
                self.increment_stat(user_id, "total_images_generated")
            elif generation_type == "image_to_image":
                self.increment_stat(user_id, "total_images_transformed")
        
        return str(result.inserted_id)
    
    def get_generation_history(self, user_id: int, limit: int = 20) -> List[Dict[str, Any]]:
        """Get image generation history"""
        gens = self.generations.find(
            {"user_id": user_id}
        ).sort("timestamp", DESCENDING).limit(limit)
        
        return list(gens)
    
    def get_generation_stats(self, user_id: int, days: int = 30) -> Dict[str, Any]:
        """Get generation statistics for a time period"""
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        pipeline = [
            {
                "$match": {
                    "user_id": user_id,
                    "timestamp": {"$gte": cutoff}
                }
            },
            {
                "$group": {
                    "_id": "$generation_type",
                    "count": {"$sum": 1},
                    "successes": {
                        "$sum": {"$cond": ["$success", 1, 0]}
                    }
                }
            }
        ]
        
        results = list(self.generations.aggregate(pipeline))
        
        stats = {
            "text_to_image": {"total": 0, "successes": 0},
            "image_to_image": {"total": 0, "successes": 0}
        }
        
        for result in results:
            gen_type = result["_id"]
            if gen_type in stats:
                stats[gen_type]["total"] = result["count"]
                stats[gen_type]["successes"] = result["successes"]
        
        return stats
    
    # ==================== ANALYTICS ====================
    
    def get_global_statistics(self) -> Dict[str, Any]:
        """Get global bot statistics"""
        total_users = self.users.count_documents({})
        active_users = self.users.count_documents({"is_active": True})
        
        # Aggregate statistics
        pipeline = [
            {
                "$group": {
                    "_id": None,
                    "total_messages": {"$sum": "$statistics.total_messages"},
                    "total_images_generated": {"$sum": "$statistics.total_images_generated"},
                    "total_images_transformed": {"$sum": "$statistics.total_images_transformed"}
                }
            }
        ]
        
        agg_stats = list(self.users.aggregate(pipeline))
        stats = agg_stats[0] if agg_stats else {}
        
        return {
            "total_users": total_users,
            "active_users": active_users,
            "total_messages": stats.get("total_messages", 0),
            "total_images_generated": stats.get("total_images_generated", 0),
            "total_images_transformed": stats.get("total_images_transformed", 0)
        }
    
    def get_active_users_last_days(self, days: int = 7) -> int:
        """Get count of active users in last N days"""
        cutoff = datetime.utcnow() - timedelta(days=days)
        return self.users.count_documents({
            "last_active": {"$gte": cutoff}
        })
    
    # ==================== ADMIN FUNCTIONS ====================
    
    def ban_user(self, user_id: int) -> bool:
        """Ban a user"""
        result = self.users.update_one(
            {"user_id": user_id},
            {"$set": {"is_banned": True, "is_active": False}}
        )
        if result.modified_count > 0:
            logger.warning(f"Banned user {user_id}")
            return True
        return False
    
    def unban_user(self, user_id: int) -> bool:
        """Unban a user"""
        result = self.users.update_one(
            {"user_id": user_id},
            {"$set": {"is_banned": False, "is_active": True}}
        )
        if result.modified_count > 0:
            logger.info(f"Unbanned user {user_id}")
            return True
        return False
    
    def is_banned(self, user_id: int) -> bool:
        """Check if user is banned"""
        user = self.get_user(user_id)
        return user.get("is_banned", False) if user else False
    
    # ==================== CLEANUP ====================
    
    def cleanup_old_conversations(self, days: int = 30) -> int:
        """Clean up old conversation records"""
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = self.conversations.delete_many({
            "timestamp": {"$lt": cutoff}
        })
        
        if result.deleted_count > 0:
            logger.info(f"Cleaned up {result.deleted_count} old conversation records")
        
        return result.deleted_count
    
    def close(self):
        """Close database connection"""
        if self.client:
            self.client.close()
            logger.info("Closed MongoDB connection")

