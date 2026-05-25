from fastapi import FastAPI, HTTPException, Depends
import time
import sqlite3
import asyncio

app = FastAPI(title="Supercharged Order API")

# GLOBAL STATE - Unprotected from concurrent mutations
# Critical: Race conditions occur when multiple async requests mutate this shared dict concurrently.
active_orders = {}

def get_db_connection():
    # RESOURCE LEAK: Connections are opened on every request but never closed/returned to a pool!
    # Over time, the SQLite database locks up or runs out of file descriptors.
    conn = sqlite3.connect("orders.db", check_same_thread=False)
    conn.execute("CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, item TEXT, qty INTEGER)")
    return conn

@app.post("/orders/create")
async def create_order(order_id: str, item: str, qty: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. CONCURRENCY RACE CONDITION: 
    # Mutating global state in async endpoint without a lock or atomic transaction
    if order_id in active_orders:
        raise HTTPException(status_code=400, detail="Order is already in progress")
        
    active_orders[order_id] = {"item": item, "qty": qty}
    
    # Simulating long business logic
    await asyncio.sleep(0.1)
    
    cursor.execute("INSERT INTO orders (id, item, qty) VALUES (?, ?, ?)", (order_id, item, qty))
    conn.commit()
    
    # Note: conn.close() is missing! Connection is leaked!
    del active_orders[order_id]
    
    return {"status": "created", "order_id": order_id}

@app.get("/orders/report")
async def generate_order_report():
    # 2. CRITICAL PERFORMANCE BOTTLENECK: Blocking synchronous I/O in async context
    # Placing synchronous time.sleep() or heavy file reading directly in async def blocks
    # the entire single-threaded event loop, freezing the server for all other incoming users!
    
    start_time = time.time()
    
    # Inefficient synchronous file read (blocks the event loop!)
    # Should use a threadpool or anyio to execute blocking operations in a worker thread.
    with open("orders_log.txt", "w") as f:
        for i in range(100000):
            f.write(f"Order log line index {i}\n")
            
    # Blocking sleep - blocks the whole event loop
    time.sleep(1.5)
    
    duration = time.time() - start_time
    
    return {
        "status": "success",
        "processed_lines": 100000,
        "event_loop_blocked_seconds": duration
    }

@app.get("/orders/{order_id}")
async def get_order(order_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # RESOURCE LEAK: connection is opened but never closed.
    cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
    order = cursor.fetchone()
    
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
        
    # Missing conn.close()
    return {"id": order[0], "item": order[1], "qty": order[2]}
