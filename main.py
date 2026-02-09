"""FastAPI webhook server for Linear automation."""
from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.responses import JSONResponse
import logging
import argparse
from datetime import datetime
from typing import Optional
from webhook_handler import WebhookHandler
from config import Config

# Parse command line arguments
parser = argparse.ArgumentParser(description='Linear Test Plan Automation Webhook Server')
parser.add_argument('--debug', action='store_true', help='Enable debug logging to debug.log')
args = parser.parse_args()

# Configure logging
log_level = logging.DEBUG if args.debug else logging.INFO
log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
date_format = '%Y-%m-%d %H:%M:%S'

handlers = [logging.StreamHandler()]  # Always log to console

# Add file handler if debug flag is set
if args.debug:
    file_handler = logging.FileHandler('debug.log', mode='a', encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(log_format, date_format))
    handlers.append(file_handler)

logging.basicConfig(
    level=log_level,
    format=log_format,
    datefmt=date_format,
    handlers=handlers
)

logger = logging.getLogger(__name__)

app = FastAPI(title="Linear Test Plan Automation", version="1.0.0")
handler = WebhookHandler()


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "ok",
        "service": "Linear Test Plan Automation",
        "version": "1.0.0"
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    # Validate configuration
    errors = Config.validate()
    if errors:
        return JSONResponse(
            status_code=503,
            content={"status": "error", "errors": errors}
        )
    
    return {"status": "healthy"}


@app.get("/webhook")
async def webhook_get():
    """GET endpoint for webhook - returns helpful error message."""
    return JSONResponse(
        status_code=405,
        content={
            "error": "Method Not Allowed",
            "message": "This endpoint only accepts POST requests from Linear webhooks",
            "expected_method": "POST",
            "received_method": "GET"
        }
    )


@app.post("/webhook")
async def webhook(
    request: Request,
    linear_signature: Optional[str] = Header(None, alias="linear-signature")
):
    """
    Handle Linear webhook events.
    
    Linear sends webhook events as POST requests with JSON payloads.
    """
    try:
        # Verify webhook secret if configured
        if Config.WEBHOOK_SECRET:
            if not linear_signature:
                raise HTTPException(status_code=401, detail="Missing signature")
            # TODO: Implement signature verification
            # For now, we'll skip this but it should be implemented for production
        
        # Parse webhook payload
        payload = await request.json()
        
        # Clear delimiter for webhook processing
        logger.debug("=" * 80)
        logger.debug("=" * 80)
        logger.info(f"Received webhook: {payload.get('type')}.{payload.get('action')}")
        logger.debug("=" * 80)
        logger.debug(f"Full webhook payload: {payload}")
        logger.debug(f"Headers: {dict(request.headers)}")
        
        # Process the event
        logger.debug("Processing webhook event...")
        result = handler.process_event(payload)
        logger.debug(f"Event processing result: {result}")
        logger.debug("=" * 80)
        logger.debug("=" * 80)
        
        # Return success response (Linear requires 200 status)
        return JSONResponse(
            status_code=200,
            content=result
        )
    
    except Exception as e:
        logger.error(f"Error handling webhook: {e}", exc_info=True)
        # Still return 200 to prevent Linear from retrying
        # Log the error for investigation
        return JSONResponse(
            status_code=200,
            content={"status": "error", "error": str(e)}
        )


if __name__ == "__main__":
    import uvicorn
    
    # Log startup information if debug mode is enabled
    if args.debug:
        startup_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        logger.debug("=" * 60)
        logger.debug(f"Linear Test Plan Automation - Server Startup")
        logger.debug(f"Startup Time: {startup_time}")
        logger.debug(f"Debug Mode: ENABLED")
        logger.debug(f"Log File: debug.log (append mode)")
        logger.debug("=" * 60)
    
    # Validate configuration on startup
    errors = Config.validate()
    if errors:
        logger.error("Configuration errors:")
        for error in errors:
            logger.error(f"  - {error}")
        logger.error("Please fix configuration errors before starting the server.")
        exit(1)
    
    if args.debug:
        logger.debug("Configuration validation passed")
        logger.debug(f"LINEAR_API_KEY: {'*' * 20} (hidden)")
        logger.debug(f"CURSOR_AGENT_USER_ID: {Config.CURSOR_AGENT_USER_ID[:8]}... (truncated)")
        logger.debug(f"DONE_STATUS_NAME: {Config.DONE_STATUS_NAME}")
        logger.debug(f"TODO_STATUS_NAME: {Config.TODO_STATUS_NAME}")
        logger.debug(f"HOST: {Config.HOST}")
        logger.debug(f"PORT: {Config.PORT}")
    
    logger.info(f"Starting server on {Config.HOST}:{Config.PORT}")
    if args.debug:
        logger.debug(f"Webhook endpoint: http://{Config.HOST}:{Config.PORT}/webhook")
        logger.debug(f"Health check: http://{Config.HOST}:{Config.PORT}/health")
    
    uvicorn.run(app, host=Config.HOST, port=Config.PORT, log_level="debug" if args.debug else "info")
