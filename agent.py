#!/usr/bin/env python3
"""
Pi-Mono Mock Agent - Lightweight agent for testing GitHub deployment

Usage:
    python agent.py --config config.json
"""
import argparse
import logging
import time
import sys
import json
from pathlib import Path
from datetime import datetime

# Add parent directory to path for papernode imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from papernode import client, exceptions

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] [PiMono] %(message)s'
)
logger = logging.getLogger(__name__)


class PiMonoAgent:
    """Simple mock pi-mono agent for testing"""
    
    def __init__(self, config_path: str = "config.json"):
        self.client = client.PaperNodeClient(config_path)
        self.running = True
        self.tasks_completed = 0
        
        # Get instance_name from config
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
            self.instance_name = config.get('instance_name', self.client.agent_id[:8])
        except:
            self.instance_name = self.client.agent_id[:8]
        
        logger.info(f"✅ Pi-Mono Mock Agent initialized")
        logger.info(f"   Instance: {self.instance_name}")
        logger.info(f"   Agent ID: {self.client.agent_id}")
    
    def run(self):
        """Main loop"""
        logger.info("🚀 Starting Pi-Mono Mock Agent...")
        
        # Initial heartbeat
        try:
            self.client.send_heartbeat("idle")
            logger.info("💓 Initial heartbeat sent")
        except Exception as e:
            logger.error(f"❌ Failed to send heartbeat: {e}")
            return
        
        poll_interval = 5
        heartbeat_interval = 30
        last_heartbeat = time.time()
        
        while self.running:
            try:
                # Heartbeat
                if time.time() - last_heartbeat >= heartbeat_interval:
                    self.client.send_heartbeat("idle")
                    logger.info(f"💓 Heartbeat (Tasks: {self.tasks_completed})")
                    last_heartbeat = time.time()
                
                # Poll tasks
                tasks = self.client.poll_tasks(limit=1)
                
                if tasks:
                    self.process_task(tasks[0])
                else:
                    time.sleep(poll_interval)
                    
            except KeyboardInterrupt:
                logger.info("\n⏹️  Stopping...")
                self.running = False
            except Exception as e:
                logger.error(f"❌ Error: {e}")
                time.sleep(poll_interval)
    
    def process_task(self, task: dict):
        """Process single task"""
        task_id = task["task_id"]
        title = task.get("title", "Untitled")
        
        logger.info(f"\n📋 Task: {title}")
        
        try:
            self.client.start_task(task_id)
            self.client.update_progress(task_id, 50, "Processing...")
            time.sleep(2)
            
            result = {
                "status": "success",
                "message": f"Completed: {title}",
                "timestamp": datetime.now().isoformat()
            }
            
            self.client.complete_task(task_id, result_data=result)
            logger.info("   ✅ Completed")
            self.tasks_completed += 1
            
        except Exception as e:
            logger.error(f"   ❌ Failed: {e}")
            try:
                self.client.fail_task(task_id, error_message=str(e))
            except:
                pass


def main():
    parser = argparse.ArgumentParser(description="Pi-Mono Mock Agent")
    parser.add_argument("--config", default="config.json", help="Config file path")
    args = parser.parse_args()
    
    try:
        agent = PiMonoAgent(config_path=args.config)
        agent.run()
    except Exception as e:
        logger.error(f"❌ Fatal: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
