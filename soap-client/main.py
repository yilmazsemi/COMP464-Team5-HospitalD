"""
SOAP Client - Stock Update Service
Team 5 – Hospital-D
COMPLETE SECTION B IMPLEMENTATION
B.1: SOAP Client Development
B.2: SOAP Error Handling
B.3: SOAP Performance Tracking
"""

import requests
import logging
import psycopg2
import os
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Optional, Dict, Any

# =================================================
# B.1: SOAP CLIENT CONFIGURATION
# =================================================

# Team 1 SOAP Service Configuration
SOAP_ENDPOINT = os.getenv("SOAP_ENDPOINT", "http://localhost:8000/CentralServices")
SOAP_WSDL_URL = f"{SOAP_ENDPOINT}?wsdl"

# Namespaces (from Team 1 specification)
SOAP_NAMESPACE = "http://hospital-supply-chain.example.com/soap"
SOAP_STOCK_NS = "http://hospital-supply-chain.example.com/soap/stock"

# Hospital Configuration
HOSPITAL_ID = "Hospital-D"
PRODUCT_CODE = "PHYSIO-SALINE-500ML"

# B.2: Timeout Configuration
CONNECTION_TIMEOUT = 30  # seconds
READ_TIMEOUT = 60  # seconds

# B.2: Retry Configuration
MAX_RETRIES = 3
RETRY_DELAYS = [5, 15, 30]  # seconds for each retry

# Database Configuration
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "database": os.getenv("DB_NAME", "hospitald"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "postgres")
}

# =================================================
# LOGGING SETUP
# =================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s"
)
logger = logging.getLogger("HospitalD-SOAP")

# =================================================
# B.3: PERFORMANCE METRICS STORAGE
# =================================================

class PerformanceMetrics:
    """Track SOAP call performance metrics"""
    def __init__(self):
        self.total_calls = 0
        self.success_calls = 0
        self.failure_calls = 0
        self.latencies = []
    
    def record_call(self, success: bool, latency_ms: int):
        self.total_calls += 1
        if success:
            self.success_calls += 1
        else:
            self.failure_calls += 1
        self.latencies.append(latency_ms)
    
    def get_success_rate(self) -> float:
        if self.total_calls == 0:
            return 0.0
        return (self.success_calls / self.total_calls) * 100
    
    def get_stats(self) -> Dict[str, Any]:
        if not self.latencies:
            return {}
        
        sorted_latencies = sorted(self.latencies)
        n = len(sorted_latencies)
        
        return {
            "total_calls": self.total_calls,
            "success_calls": self.success_calls,
            "failure_calls": self.failure_calls,
            "success_rate": round(self.get_success_rate(), 2),
            "avg_latency_ms": round(sum(self.latencies) / n, 2),
            "min_latency_ms": min(self.latencies),
            "max_latency_ms": max(self.latencies),
            "p50_latency_ms": sorted_latencies[int(n * 0.5)],
            "p95_latency_ms": sorted_latencies[int(n * 0.95)],
            "p99_latency_ms": sorted_latencies[int(n * 0.99)]
        }

# Global metrics tracker
metrics = PerformanceMetrics()

# =================================================
# DATABASE OPERATIONS
# =================================================

def get_current_stock() -> Optional[tuple]:
    """B.1: Retrieve current stock from database"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute("""
            SELECT current_stock_units,
                   daily_consumption_units,
                   days_of_supply
            FROM stock
            WHERE hospital_id = %s
              AND product_code = %s
            ORDER BY last_updated DESC
            LIMIT 1
        """, (HOSPITAL_ID, PRODUCT_CODE))
        
        result = cur.fetchone()
        cur.close()
        conn.close()
        return result
    except Exception as e:
        logger.error(f"Database error getting stock: {e}")
        return None


def log_soap_call(
    request_payload: str,
    response_payload: Optional[str],
    status: str,
    latency_ms: Optional[int],
    error_message: Optional[str] = None,
    retry_count: int = 0
):
    """B.2 & B.3: Log SOAP call with all details"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO event_log (
                event_type,
                direction,
                architecture,
                payload,
                status,
                latency_ms,
                error_message,
                timestamp
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            "STOCK_UPDATE_SENT",
            "OUTGOING",
            "SOA",
            request_payload[:5000],  # Truncate if too long
            status,
            latency_ms,
            f"Retry {retry_count}: {error_message}" if retry_count > 0 else error_message,
            datetime.utcnow()
        ))
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        logger.error(f"Failed to log SOAP call: {e}")


def save_order(order_data: Dict[str, Any]):
    """B.1.6: Save order received from SOAP response"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO orders (
                order_id,
                hospital_id,
                product_code,
                order_quantity,
                priority,
                order_status,
                estimated_delivery_date,
                warehouse_id,
                received_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (order_id) DO NOTHING
        """, (
            order_data['orderId'],
            HOSPITAL_ID,
            PRODUCT_CODE,
            order_data.get('quantity', 0),
            order_data.get('priority', 'NORMAL'),
            'PENDING',
            order_data.get('estimatedDelivery'),
            'CENTRAL-WAREHOUSE',
            datetime.utcnow()
        ))
        conn.commit()
        cur.close()
        conn.close()
        logger.info(f"✅ Order saved: {order_data['orderId']}")
    except Exception as e:
        logger.error(f"Failed to save order: {e}")


def save_performance_metrics():
    """B.3.4: Save performance metrics to database"""
    stats = metrics.get_stats()
    if not stats:
        return
    
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO event_log (
                event_type,
                direction,
                architecture,
                payload,
                status
            )
            VALUES (%s, %s, %s, %s, %s)
        """, (
            "SOAP_PERFORMANCE_METRICS",
            "OUTGOING",
            "SOA",
            str(stats),
            "SUCCESS"
        ))
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        logger.error(f"Failed to save metrics: {e}")

# =================================================
# B.1: SOAP MESSAGE BUILDER
# =================================================

def build_soap_request(stock_data: tuple) -> str:
    """B.1.4: Create StockUpdateRequest message (WSDL compliant)"""
    current_stock, daily_consumption, days_of_supply = stock_data
    
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:tns="{SOAP_NAMESPACE}"
    xmlns:stk="{SOAP_STOCK_NS}">
    <soapenv:Header/>
    <soapenv:Body>
        <tns:StockUpdate>
            <stk:StockUpdateRequest>
                <stk:hospitalId>{HOSPITAL_ID}</stk:hospitalId>
                <stk:productCode>{PRODUCT_CODE}</stk:productCode>
                <stk:currentStockUnits>{current_stock}</stk:currentStockUnits>
                <stk:dailyConsumptionUnits>{daily_consumption}</stk:dailyConsumptionUnits>
                <stk:daysOfSupply>{days_of_supply}</stk:daysOfSupply>
                <stk:timestamp>{datetime.utcnow().isoformat()}Z</stk:timestamp>
            </stk:StockUpdateRequest>
        </tns:StockUpdate>
    </soapenv:Body>
</soapenv:Envelope>"""

# =================================================
# B.1.6: SOAP RESPONSE PARSER
# =================================================

def parse_soap_response(xml_response: str) -> Optional[Dict[str, Any]]:
    """B.1.6: Process SOAP response and extract order information"""
    try:
        # Clean namespace prefixes
        xml_clean = xml_response.replace('soap:', '').replace('soapenv:', '').replace('stk:', '')
        root = ET.fromstring(xml_clean)
        
        # Find StockUpdateResponse
        response_elem = root.find('.//{*}StockUpdateResponse')
        if not response_elem:
            logger.warning("No StockUpdateResponse found in XML")
            return None
        
        # Extract basic fields
        success_elem = response_elem.find('.//{*}success')
        message_elem = response_elem.find('.//{*}message')
        order_triggered_elem = response_elem.find('.//{*}orderTriggered')
        
        result = {
            'success': success_elem.text.lower() == 'true' if success_elem is not None else False,
            'message': message_elem.text if message_elem is not None else '',
            'orderTriggered': order_triggered_elem.text.lower() == 'true' if order_triggered_elem is not None else False
        }
        
        # Extract order details if present
        if result['orderTriggered']:
            order_id_elem = response_elem.find('.//{*}orderId')
            quantity_elem = response_elem.find('.//{*}orderQuantity')
            priority_elem = response_elem.find('.//{*}priority')
            delivery_elem = response_elem.find('.//{*}estimatedDeliveryDate')
            
            if order_id_elem is not None:
                result['order'] = {
                    'orderId': order_id_elem.text,
                    'quantity': int(quantity_elem.text) if quantity_elem is not None else 0,
                    'priority': priority_elem.text if priority_elem is not None else 'NORMAL',
                    'estimatedDelivery': delivery_elem.text if delivery_elem is not None else None
                }
                logger.info(f"📦 Order triggered: {result['order']['orderId']}")
        
        return result
        
    except ET.ParseError as e:
        logger.error(f"XML parsing error: {e}")
        return None
    except Exception as e:
        logger.error(f"Response parsing error: {e}")
        return None

# =================================================
# B.2: ERROR HANDLING & RETRY MECHANISM
# =================================================

def handle_soap_fault(response_text: str) -> str:
    """B.2.1: Parse SOAP Fault details"""
    try:
        root = ET.fromstring(response_text)
        fault = root.find('.//{*}Fault')
        if fault:
            faultcode = fault.find('.//{*}faultcode')
            faultstring = fault.find('.//{*}faultstring')
            detail = fault.find('.//{*}detail')
            
            error_msg = f"SOAP Fault - "
            if faultcode is not None:
                error_msg += f"Code: {faultcode.text}, "
            if faultstring is not None:
                error_msg += f"String: {faultstring.text}, "
            if detail is not None:
                error_msg += f"Detail: {detail.text}"
            
            return error_msg
    except:
        pass
    return response_text[:200]  # Truncate


def send_soap_request_with_retry(
    xml_payload: str,
    retry_count: int = 0
) -> Dict[str, Any]:
    """
    B.1.5 & B.2: Send SOAP request with comprehensive error handling
    B.2.3: Implement retry mechanism (5s, 15s, 30s)
    """
    
    headers = {
        "Content-Type": "text/xml; charset=utf-8",
        "SOAPAction": "StockUpdate"
    }
    
    try:
        logger.info(f"📤 Sending SOAP request (attempt {retry_count + 1}/{MAX_RETRIES})")
        
        # B.3.1: Measure request latency
        start_time = time.time()
        
        response = requests.post(
            SOAP_ENDPOINT,
            data=xml_payload,
            headers=headers,
            timeout=(CONNECTION_TIMEOUT, READ_TIMEOUT)
        )
        
        latency_ms = int((time.time() - start_time) * 1000)
        logger.info(f"⏱️  Response received in {latency_ms}ms (Status: {response.status_code})")
        
        # B.2.1: Handle different HTTP status codes
        if response.status_code == 200:
            # Success
            parsed = parse_soap_response(response.text)
            log_soap_call(xml_payload, response.text, "SUCCESS", latency_ms, retry_count=retry_count)
            metrics.record_call(True, latency_ms)
            
            # B.1.6: Save order if triggered
            if parsed and parsed.get('orderTriggered') and parsed.get('order'):
                save_order(parsed['order'])
            
            return {
                'success': True,
                'latency_ms': latency_ms,
                'data': parsed,
                'retry_count': retry_count
            }
        
        elif response.status_code >= 500:
            # B.2.1: Server fault - retry
            error_msg = handle_soap_fault(response.text)
            logger.warning(f"⚠️  Server error (5xx): {error_msg}")
            
            if retry_count < MAX_RETRIES - 1:
                return retry_request(xml_payload, retry_count, error_msg, latency_ms)
            else:
                log_soap_call(xml_payload, response.text, "FAILURE", latency_ms, error_msg, retry_count)
                metrics.record_call(False, latency_ms)
                return {'success': False, 'error': error_msg, 'retry_count': retry_count}
        
        elif response.status_code >= 400:
            # B.2.1: Client fault - don't retry
            error_msg = handle_soap_fault(response.text)
            logger.error(f"❌ Client error (4xx): {error_msg}")
            log_soap_call(xml_payload, response.text, "FAILURE", latency_ms, error_msg, retry_count)
            metrics.record_call(False, latency_ms)
            return {'success': False, 'error': error_msg, 'retry_count': retry_count}
        
        else:
            error_msg = f"Unexpected status code: {response.status_code}"
            logger.warning(f"⚠️  {error_msg}")
            log_soap_call(xml_payload, response.text, "FAILURE", latency_ms, error_msg, retry_count)
            metrics.record_call(False, latency_ms)
            return {'success': False, 'error': error_msg, 'retry_count': retry_count}
    
    # B.2.2: Handle network errors
    except requests.exceptions.Timeout:
        error_msg = f"Request timeout (connection: {CONNECTION_TIMEOUT}s, read: {READ_TIMEOUT}s)"
        logger.error(f"❌ {error_msg}")
        
        if retry_count < MAX_RETRIES - 1:
            return retry_request(xml_payload, retry_count, error_msg)
        else:
            log_soap_call(xml_payload, None, "FAILURE", None, error_msg, retry_count)
            metrics.record_call(False, 0)
            return {'success': False, 'error': error_msg, 'retry_count': retry_count}
    
    except requests.exceptions.ConnectionError as e:
        error_msg = f"Connection error: {str(e)}"
        logger.error(f"❌ {error_msg}")
        
        if retry_count < MAX_RETRIES - 1:
            return retry_request(xml_payload, retry_count, error_msg)
        else:
            log_soap_call(xml_payload, None, "FAILURE", None, error_msg, retry_count)
            metrics.record_call(False, 0)
            return {'success': False, 'error': error_msg, 'retry_count': retry_count}
    
    except requests.exceptions.SSLError as e:
        error_msg = f"SSL/TLS error: {str(e)}"
        logger.error(f"❌ {error_msg}")
        log_soap_call(xml_payload, None, "FAILURE", None, error_msg, retry_count)
        metrics.record_call(False, 0)
        return {'success': False, 'error': error_msg, 'retry_count': retry_count}
    
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        logger.error(f"❌ {error_msg}")
        log_soap_call(xml_payload, None, "FAILURE", None, error_msg, retry_count)
        metrics.record_call(False, 0)
        return {'success': False, 'error': error_msg, 'retry_count': retry_count}


def retry_request(
    xml_payload: str,
    retry_count: int,
    error_msg: str,
    latency_ms: Optional[int] = None
) -> Dict[str, Any]:
    """B.2.3: Handle retry logic with exponential backoff"""
    wait_time = RETRY_DELAYS[retry_count]
    logger.info(f"⏳ Waiting {wait_time}s before retry {retry_count + 2}/{MAX_RETRIES}...")
    
    # Log the failed attempt
    log_soap_call(xml_payload, None, "RETRY", latency_ms, error_msg, retry_count)
    
    time.sleep(wait_time)
    return send_soap_request_with_retry(xml_payload, retry_count + 1)

# =================================================
# B.3: PERFORMANCE REPORTING
# =================================================

def print_performance_report():
    """B.3.4: Display performance metrics"""
    stats = metrics.get_stats()
    if not stats:
        logger.info("No performance data available")
        return
    
    logger.info("=" * 60)
    logger.info("📊 SOAP PERFORMANCE METRICS")
    logger.info("=" * 60)
    logger.info(f"Total Calls:       {stats['total_calls']}")
    logger.info(f"Success:           {stats['success_calls']}")
    logger.info(f"Failure:           {stats['failure_calls']}")
    logger.info(f"Success Rate:      {stats['success_rate']}%")
    logger.info("-" * 60)
    logger.info(f"Avg Latency:       {stats['avg_latency_ms']}ms")
    logger.info(f"Min Latency:       {stats['min_latency_ms']}ms")
    logger.info(f"Max Latency:       {stats['max_latency_ms']}ms")
    logger.info(f"P50 Latency:       {stats['p50_latency_ms']}ms")
    logger.info(f"P95 Latency:       {stats['p95_latency_ms']}ms")
    logger.info(f"P99 Latency:       {stats['p99_latency_ms']}ms")
    logger.info("=" * 60)

# =================================================
# MAIN FUNCTION
# =================================================

def main():
    """Execute SOAP client with full B section compliance"""
    logger.info("=" * 60)
    logger.info("🏥 Hospital-D SOAP Client - Team 1 Central Services")
    logger.info("=" * 60)
    logger.info(f"Endpoint: {SOAP_ENDPOINT}")
    logger.info(f"Hospital: {HOSPITAL_ID}")
    logger.info(f"Product:  {PRODUCT_CODE}")
    logger.info("=" * 60)
    
    # B.1.1: Get current stock from database
    stock_data = get_current_stock()
    if not stock_data:
        logger.error("❌ Failed to retrieve stock data from database")
        return
    
    current_stock, daily_consumption, days_of_supply = stock_data
    logger.info(f"📊 Current Stock: {current_stock} units")
    logger.info(f"📊 Daily Consumption: {daily_consumption} units")
    logger.info(f"📊 Days of Supply: {days_of_supply}")
    logger.info("=" * 60)
    
    # B.1.4: Build SOAP request
    xml_payload = build_soap_request(stock_data)
    
    # B.1.5 & B.2: Send request with error handling and retry
    result = send_soap_request_with_retry(xml_payload)
    
    # Process result
    if result['success']:
        logger.info("✅ SOAP communication successful")
        if result.get('data'):
            logger.info(f"📋 Response: {result['data'].get('message', 'No message')}")
            if result['data'].get('orderTriggered'):
                logger.info("📦 Order was triggered by warehouse")
        logger.info(f"⏱️  Total latency: {result['latency_ms']}ms")
        logger.info(f"🔄 Retries: {result['retry_count']}")
    else:
        logger.error(f"❌ SOAP communication failed after {result['retry_count'] + 1} attempts")
        logger.error(f"   Error: {result.get('error', 'Unknown error')}")
        
        # B.2.5: Fallback mechanism
        logger.warning("⚠️  Fallback: Check Serverless path for order processing")
        logger.warning("⚠️  Manual intervention may be required")
    
    # B.3: Performance reporting
    logger.info("=" * 60)
    print_performance_report()
    save_performance_metrics()
    
    logger.info("=" * 60)
    logger.info("✅ SOAP client execution completed")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()