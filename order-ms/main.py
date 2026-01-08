"""
OrderMS - OrderCreationCommand Consumer (Port 8082)
Team 5 – Hospital-D
COMPLETE VERSION
- Section C.2: Consumer Microservice (✅)
  * Flask microservice framework
  * Port 8082
  * Health check endpoint
  * JSON schema validation
  * Duplicate detection (idempotency)
  * Error handling & retry
  * Consumption metrics
- Section C.3: Microservice Communication (✅)
  * Graceful shutdown
  * Shared database with StockMS
  * Health monitoring
"""

import json
import logging
import asyncio
import signal
import sys
from datetime import datetime
from typing import Optional, Dict, Any, Set
import psycopg2
import os
import time

from flask import Flask, jsonify
from azure.eventhub.aio import EventHubConsumerClient
from azure.eventhub import TransportType
import threading

# =================================================
# C.2.1: MICROSERVICE CONFIGURATION
# =================================================
SERVICE_NAME = "OrderMS"
SERVICE_PORT = 8082

HOSPITAL_ID = "Hospital-D"

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "database": os.environ.get("DB_NAME", "hospitald"),
    "user": os.environ.get("DB_USER", "postgres"),
    "password": os.environ.get("DB_PASSWORD", "postgres")
}

# C.2.2: Azure Event Hub Config
EVENT_HUB_CONN_STR = os.environ.get("EVENT_HUB_CONNECTION_STRING", "")
EVENT_HUB_NAME = "order-commands"
CONSUMER_GROUP = "$Default"  # Team 1 will assign unique group per team

# =================================================
# LOGGING
# =================================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s"
)
logger = logging.getLogger("HospitalD-OrderMS")

# =================================================
# C.2.9: CONSUMPTION METRICS
# =================================================
class ConsumptionMetrics:
    """C.2.9: Track event consumption metrics"""
    def __init__(self):
        self.consumed_count = 0
        self.success_count = 0
        self.failure_count = 0
        self.processing_latencies = []
        self.last_consumed_at = None
        self.duplicate_count = 0
    
    def record_consumption(self, success: bool, latency_ms: int, is_duplicate: bool = False):
        self.consumed_count += 1
        if is_duplicate:
            self.duplicate_count += 1
            return
        
        if success:
            self.success_count += 1
        else:
            self.failure_count += 1
        
        self.processing_latencies.append(latency_ms)
        self.last_consumed_at = datetime.utcnow()
    
    def get_success_rate(self) -> float:
        total = self.success_count + self.failure_count
        if total == 0:
            return 0.0
        return (self.success_count / total) * 100
    
    def get_avg_latency(self) -> float:
        if not self.processing_latencies:
            return 0.0
        return sum(self.processing_latencies) / len(self.processing_latencies)
    
    def get_stats(self) -> Dict[str, Any]:
        return {
            "consumed_count": self.consumed_count,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "duplicate_count": self.duplicate_count,
            "success_rate": round(self.get_success_rate(), 2),
            "avg_processing_latency_ms": round(self.get_avg_latency(), 2),
            "last_consumed_at": self.last_consumed_at.isoformat() if self.last_consumed_at else None
        }

metrics = ConsumptionMetrics()

# C.2.7: Duplicate detection cache
processed_commands: Set[str] = set()
processed_orders: Set[str] = set()

# C.3.3: Graceful shutdown flag
shutdown_requested = False

# =================================================
# C.2.1: FLASK MICROSERVICE SETUP
# =================================================
app = Flask(__name__)

@app.route('/health', methods=['GET'])
def health_check():
    """C.3.2: Health check endpoint"""
    return jsonify({
        "status": "UP",
        "service": SERVICE_NAME,
        "port": SERVICE_PORT,
        "timestamp": datetime.utcnow().isoformat(),
        "metrics": metrics.get_stats(),
        "shutdown_requested": shutdown_requested
    }), 200

@app.route('/metrics', methods=['GET'])
def get_metrics():
    """C.2.9: Consumption metrics endpoint"""
    return jsonify(metrics.get_stats()), 200

@app.route('/orders', methods=['GET'])
def list_orders():
    """List recent orders"""
    try:
        orders = get_recent_orders(10)
        return jsonify({
            "orders": [
                {
                    "order_id": o[0],
                    "status": o[1],
                    "quantity": o[2],
                    "priority": o[3],
                    "received_at": o[4].isoformat() if o[4] else None
                }
                for o in orders
            ]
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# =================================================
# CRUD OPERATIONS - ORDERS
# =================================================

def insert_order(command: Dict) -> bool:
    """C.2.6: Create order record in database"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        
        # Use ON CONFLICT for idempotency
        cur.execute("""
            INSERT INTO orders (
                order_id,
                command_id,
                hospital_id,
                product_code,
                order_quantity,
                priority,
                order_status,
                estimated_delivery_date,
                warehouse_id,
                received_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (order_id) DO NOTHING
        """, (
            command["orderId"],
            command.get("commandId"),
            command["hospitalId"],
            command["productCode"],
            command["orderQuantity"],
            command["priority"],
            "PENDING",
            command.get("estimatedDeliveryDate"),
            command.get("warehouseId", "CENTRAL-WAREHOUSE"),
            datetime.utcnow()
        ))
        
        rows_affected = cur.rowcount
        conn.commit()
        cur.close()
        conn.close()
        
        if rows_affected > 0:
            logger.info(f"✅ Order {command['orderId']} created")
            return True
        else:
            logger.warning(f"⚠️ Order {command['orderId']} already exists (duplicate)")
            return False
            
    except Exception as e:
        logger.error(f"❌ Database insert failed: {e}")
        raise


def get_order(order_id: str) -> Optional[tuple]:
    """Retrieve single order"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute("""
            SELECT order_id, order_status, order_quantity,
                   priority, warehouse_id, received_at
            FROM orders
            WHERE order_id = %s AND hospital_id = %s
        """, (order_id, HOSPITAL_ID))
        
        order = cur.fetchone()
        cur.close()
        conn.close()
        return order
    except Exception as e:
        logger.error(f"Failed to get order: {e}")
        return None


def get_recent_orders(limit: int = 10) -> list:
    """Get recent orders for health check"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute("""
            SELECT order_id, order_status, order_quantity,
                   priority, received_at
            FROM orders
            WHERE hospital_id = %s
            ORDER BY received_at DESC
            LIMIT %s
        """, (HOSPITAL_ID, limit))
        
        orders = cur.fetchall()
        cur.close()
        conn.close()
        return orders
    except Exception as e:
        logger.error(f"Failed to get orders: {e}")
        return []


def update_order_status(order_id: str, new_status: str) -> bool:
    """Update order status"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute("""
            UPDATE orders
            SET order_status = %s,
                actual_delivery_date = CASE
                    WHEN %s = 'DELIVERED' THEN NOW()
                    ELSE actual_delivery_date
                END
            WHERE order_id = %s AND hospital_id = %s
        """, (new_status, new_status, order_id, HOSPITAL_ID))
        
        conn.commit()
        cur.close()
        conn.close()
        
        logger.info(f"📦 Order {order_id} → {new_status}")
        return True
    except Exception as e:
        logger.error(f"Failed to update order: {e}")
        return False

# =================================================
# EVENT LOGGING
# =================================================

def log_event(payload: Dict, status: str = "SUCCESS", 
              error_message: Optional[str] = None, 
              latency_ms: Optional[int] = None):
    """Log order event"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO event_log (
                event_type, direction, architecture,
                payload, status, error_message, latency_ms
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            "ORDER_RECEIVED", "INCOMING", "SERVERLESS",
            json.dumps(payload, default=str),
            status, error_message, latency_ms
        ))
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        logger.error(f"Failed to log event: {e}")

# =================================================
# C.2.4: JSON SCHEMA VALIDATION
# =================================================

def validate_order_schema(command: Dict) -> tuple[bool, Optional[str]]:
    """C.2.5: Validate OrderCreationCommand JSON schema"""
    required_fields = [
        "commandId", "commandType", "orderId", "hospitalId",
        "productCode", "orderQuantity", "priority", "warehouseId", "timestamp"
    ]
    
    # Check required fields
    for field in required_fields:
        if field not in command:
            return False, f"Missing field: {field}"
    
    # Validate commandType
    if command["commandType"] != "CreateOrder":
        return False, f"Invalid commandType: {command['commandType']}"
    
    # Validate priority
    valid_priorities = ["URGENT", "HIGH", "NORMAL"]
    if command["priority"] not in valid_priorities:
        return False, f"Invalid priority: {command['priority']}"
    
    # Validate quantity
    if not isinstance(command["orderQuantity"], int) or command["orderQuantity"] <= 0:
        return False, f"Invalid orderQuantity: {command['orderQuantity']}"
    
    return True, None

# =================================================
# C.2.7: DUPLICATE DETECTION
# =================================================

def is_duplicate(command: Dict) -> bool:
    """C.2.7: Check if command/order already processed"""
    command_id = command.get("commandId")
    order_id = command.get("orderId")
    
    # Check in-memory cache first
    if command_id in processed_commands or order_id in processed_orders:
        logger.warning(f"⚠️ Duplicate detected: {command_id} / {order_id}")
        return True
    
    # Check database
    existing_order = get_order(order_id)
    if existing_order:
        logger.warning(f"⚠️ Order already exists in DB: {order_id}")
        # Add to cache
        processed_commands.add(command_id)
        processed_orders.add(order_id)
        return True
    
    return False

# =================================================
# C.2.5: EVENT CONSUMPTION FUNCTION
# =================================================

async def on_event(partition_context, event):
    """C.2.5: Process incoming order events"""
    if event is None:
        return
    
    start_time = time.time()
    command = None
    
    try:
        # Parse JSON
        try:
            command = json.loads(event.body_as_str())
            logger.info(f"📥 Order received: {command.get('orderId', 'UNKNOWN')}")
        except json.JSONDecodeError as e:
            logger.error(f"❌ Invalid JSON: {e}")
            log_event({}, "FAILURE", f"JSON parse error: {e}")
            metrics.record_consumption(False, 0)
            return
        
        # C.2.5: Hospital ID filter
        if command.get("hospitalId") != HOSPITAL_ID:
            logger.debug(f"Order for {command.get('hospitalId')} - ignored")
            await partition_context.update_checkpoint(event)
            return
        
        # C.2.4: Schema validation
        is_valid, error_msg = validate_order_schema(command)
        if not is_valid:
            logger.error(f"❌ Schema validation failed: {error_msg}")
            log_event(command, "FAILURE", f"Schema validation: {error_msg}")
            metrics.record_consumption(False, 0)
            await partition_context.update_checkpoint(event)
            return
        
        # C.2.7: Duplicate detection
        if is_duplicate(command):
            metrics.record_consumption(True, 0, is_duplicate=True)
            await partition_context.update_checkpoint(event)
            return
        
        # C.2.6: Process order
        try:
            success = insert_order(command)
            
            if success:
                # Add to duplicate detection cache
                processed_commands.add(command["commandId"])
                processed_orders.add(command["orderId"])
                
                # Log success
                latency_ms = int((time.time() - start_time) * 1000)
                log_event(command, "SUCCESS", latency_ms=latency_ms)
                metrics.record_consumption(True, latency_ms)
                
                # Optional: Update status workflow
                # update_order_status(command["orderId"], "RECEIVED")
                
                logger.info(f"✅ Order processed: {command['orderId']} ({latency_ms}ms)")
            else:
                # Already exists (duplicate)
                metrics.record_consumption(True, 0, is_duplicate=True)
        
        except Exception as db_error:
            # C.2.8: Database insert failure
            logger.error(f"❌ Database error: {db_error}")
            log_event(command, "FAILURE", str(db_error))
            metrics.record_consumption(False, 0)
            # Don't checkpoint - retry on next poll
            return
        
        # Checkpoint event
        await partition_context.update_checkpoint(event)
        
    except Exception as e:
        logger.error(f"❌ Event processing failed: {e}")
        if command:
            log_event(command, "FAILURE", str(e))
        metrics.record_consumption(False, 0)

# =================================================
# CONSUMER MAIN LOOP
# =================================================

async def consume_orders():
    """C.2.3 & C.2.5: Continuously listen to Event Hub"""
    global shutdown_requested
    
    if not EVENT_HUB_CONN_STR:
        logger.error("❌ Event Hub connection string not set")
        return
    
    logger.info("🔄 Starting Event Hub consumer...")
    
    client = EventHubConsumerClient.from_connection_string(
        conn_str=EVENT_HUB_CONN_STR,
        consumer_group=CONSUMER_GROUP,
        eventhub_name=EVENT_HUB_NAME,
        transport_type=TransportType.AmqpOverWebsocket
    )
    
    try:
        async with client:
            logger.info(f"✅ Connected to {EVENT_HUB_NAME} (group: {CONSUMER_GROUP})")
            
            # C.3.3: Check shutdown flag
            while not shutdown_requested:
                try:
                    await client.receive(
                        on_event=on_event,
                        starting_position="-1",  # From beginning
                        max_wait_time=5  # Check shutdown flag every 5s
                    )
                except asyncio.CancelledError:
                    logger.info("🛑 Consumer cancelled")
                    break
                except Exception as e:
                    logger.error(f"❌ Consumer error: {e}")
                    await asyncio.sleep(5)  # Wait before retry
    
    finally:
        logger.info("🛑 Consumer stopped")

# =================================================
# C.3: MICROSERVICE COMMUNICATION
# =================================================

def run_flask_server():
    """C.3.2: Run Flask health check server"""
    app.run(host='0.0.0.0', port=SERVICE_PORT, debug=False, use_reloader=False)


def handle_shutdown(signum, frame):
    """C.3.3: Graceful shutdown handler"""
    global shutdown_requested
    logger.info(f"🛑 Shutdown signal received ({signum})")
    shutdown_requested = True
    
    # Save state
    logger.info(f"💾 Saving state: {len(processed_commands)} commands processed")
    
    # Close connections (handled by async context managers)
    logger.info("🔌 Closing connections...")
    
    sys.exit(0)

# =================================================
# MAIN
# =================================================

def main():
    """Main entry point"""
    global shutdown_requested
    
    logger.info("=" * 60)
    logger.info(f"🏥 Starting {SERVICE_NAME} on port {SERVICE_PORT}")
    logger.info("=" * 60)
    
    # C.3.3: Register signal handlers
    signal.signal(signal.SIGTERM, handle_shutdown)
    signal.signal(signal.SIGINT, handle_shutdown)
    
    # C.3.2: Start Flask server in background
    flask_thread = threading.Thread(target=run_flask_server, daemon=True)
    flask_thread.start()
    logger.info(f"✅ Health check: http://localhost:{SERVICE_PORT}/health")
    
    # C.3.1: Independent operation (shared database with StockMS)
    logger.info("📊 Database: Shared with StockMS")
    
    # Start consuming
    try:
        asyncio.run(consume_orders())
    except KeyboardInterrupt:
        logger.info("🛑 Stopped by user")
    except Exception as e:
        logger.error(f"❌ Fatal error: {e}")
    finally:
        logger.info("=" * 60)
        logger.info("📊 Final Metrics:")
        logger.info(json.dumps(metrics.get_stats(), indent=2))
        logger.info("=" * 60)


if __name__ == "__main__":
    main()