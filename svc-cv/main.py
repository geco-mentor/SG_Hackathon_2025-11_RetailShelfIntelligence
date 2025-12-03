"""
CV Inference Microservice - FastAPI Application
Production-ready inference with YOLO and quality checks
"""
import os
import time
import logging
from pathlib import Path
from typing import Dict
import yaml
import cv2
import numpy as np
import requests
from io import BytesIO
from dotenv import load_dotenv

# Load environment variables from .env file in the same directory as this script
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)

from fastapi import FastAPI, HTTPException, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from models import (
    PredictRequest, PredictResponse, Detection, PriceTag,
    QualityCheck, HealthResponse
)
from inference import InferenceEngine
from quality import QualityChecker
from planogram_checker import PlanogramChecker
from depth_estimator import DepthEstimator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load configuration
CONFIG_PATH = os.getenv('CONFIG_PATH', 'config.yml')
with open(CONFIG_PATH, 'r') as f:
    config = yaml.safe_load(f)

# Initialize FastAPI
app = FastAPI(
    title="CV Inference Service",
    description="Production-ready shelf detection with YOLO and quality checks",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global instances
inference_engine: InferenceEngine = None
quality_checker: QualityChecker = None
planogram_checker: PlanogramChecker = None
depth_estimator: DepthEstimator = None


@app.on_event("startup")
async def startup_event():
    """Initialize inference engine and quality checker"""
    global inference_engine, quality_checker, planogram_checker, depth_estimator

    logger.info("🚀 Starting CV Inference Service")
    logger.info(f"Config loaded from: {CONFIG_PATH}")

    try:
        # Initialize inference engine
        inference_engine = InferenceEngine(config)
        logger.info("✅ Inference engine initialized")

        # Initialize quality checker
        quality_checker = QualityChecker(config.get('quality', {}))
        logger.info("✅ Quality checker initialized")

        # Initialize planogram checker (uses product catalog from inference engine)
        if hasattr(inference_engine, 'product_catalog') and inference_engine.product_catalog:
            planogram_checker = PlanogramChecker(inference_engine.product_catalog)
            logger.info("✅ Planogram checker initialized")
        else:
            logger.warning("⚠️  Planogram checker not initialized (no product catalog)")

        # Initialize depth estimator
        try:
            depth_estimator = DepthEstimator(model_size='small', use_gpu=False)
            logger.info("✅ Depth estimator initialized")
        except Exception as e:
            logger.warning(f"⚠️  Depth estimator initialization failed: {e}")
            logger.warning("   Depth counting will be disabled")

        logger.info("🎉 Service ready!")

    except Exception as e:
        logger.error(f"❌ Startup failed: {e}")
        raise


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "svc-cv",
        "version": "1.0.0",
        "status": "healthy"
    }


@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint"""
    model_loaded = inference_engine is not None and inference_engine.model is not None
    device = inference_engine.get_device() if model_loaded else "unknown"
    
    return HealthResponse(
        status="healthy" if model_loaded else "unhealthy",
        service="svc-cv",
        model_loaded=model_loaded,
        device=device
    )


@app.post("/predict", response_model=PredictResponse)
async def predict(request: PredictRequest):
    """
    Run inference on shelf image
    
    Args:
        request: PredictRequest with scan_id, store_id, category, image_url
        
    Returns:
        PredictResponse with detections, quality checks, and metrics
    """
    start_time = time.time()
    
    try:
        logger.info(f"Processing scan {request.scan_id} for {request.store_id}/{request.category}")
        
        # Load image
        image = load_image(request.image_url)
        
        if image is None:
            raise HTTPException(status_code=400, detail="Failed to load image")
        
        # Run inference
        detections_raw, price_tags_raw, inference_metrics = inference_engine.predict(image)

        # Run quality check
        quality_ok, quality_issues, quality_metrics = quality_checker.check(
            image,
            detections_raw
        )

        # Run depth estimation if available
        if depth_estimator is not None:
            try:
                # Get product dimensions from catalog
                product_dimensions = {}
                if hasattr(inference_engine, 'product_catalog') and inference_engine.product_catalog:
                    for sku, product in inference_engine.product_catalog.items():
                        dims = product.get('dimensions', {})
                        if dims:
                            product_dimensions[sku] = (
                                dims.get('width_cm', 8.0),
                                dims.get('height_cm', 28.0),
                                dims.get('depth_cm', 7.0)
                            )

                # Analyze depth for all detections
                detections_raw = depth_estimator.analyze_shelf_depth(
                    image, detections_raw, product_dimensions
                )
                logger.debug(f"Depth analysis complete for {len(detections_raw)} detections")
            except Exception as e:
                logger.warning(f"⚠️  Depth analysis failed: {e}")
                # Continue without depth analysis

        # Build response
        detections = [
            Detection(
                sku=d['sku'],
                conf=d['conf'],
                bbox=d['bbox'],
                class_id=d.get('class_id'),
                class_name=d.get('class_name'),
                depth_count=d.get('depth_count', 1)
            )
            for d in detections_raw
        ]

        # Calculate SKU counts (how many instances of each product)
        sku_counts = {}
        for d in detections_raw:
            sku = d['sku']
            if sku != 'UNKNOWN':  # Only count identified products
                sku_counts[sku] = sku_counts.get(sku, 0) + 1

        price_tags = [
            PriceTag(
                sku_hint=p.get('sku_hint'),
                price_detected=p['price_detected'],
                bbox=p['bbox'],
                confidence=p.get('confidence')
            )
            for p in price_tags_raw
        ]

        quality = QualityCheck(
            ok=quality_ok,
            issues=quality_issues,
            metrics=quality_metrics
        )

        total_latency = (time.time() - start_time) * 1000

        # Log metrics
        if config.get('performance', {}).get('log_metrics', True):
            log_scan_metrics(request.scan_id, len(detections), total_latency, inference_metrics)

        response = PredictResponse(
            scan_id=request.scan_id,
            quality=quality,
            detections=detections,
            sku_counts=sku_counts,
            price_tags=price_tags,
            latency_ms=total_latency,
            metrics=inference_metrics
        )
        
        # Log SKU counts for debugging
        sku_count_str = ", ".join([f"{sku}={count}" for sku, count in sku_counts.items()])
        logger.info(f"✅ Scan {request.scan_id}: {len(detections)} detections "
                   f"({len(sku_counts)} unique SKUs: {sku_count_str}), "
                   f"quality={'OK' if quality_ok else 'FAIL'}, {total_latency:.1f}ms")
        
        return response
        
    except Exception as e:
        logger.error(f"❌ Prediction failed for {request.scan_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")


@app.post("/quality")
async def check_quality(file: UploadFile = File(...)):
    """
    Check image quality for real-time camera feedback.
    Returns quality metrics without saving the image or running full inference.
    """
    try:
        # Read uploaded file
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if image is None:
            raise HTTPException(status_code=400, detail="Failed to decode image")

        # Run quality check without detections (fast check)
        quality_ok, quality_issues, quality_metrics = quality_checker.check(image, [])

        # Determine status for UI
        status = "good" if quality_ok else "poor"
        if not quality_ok and len(quality_issues) <= 1:
            status = "fair"

        # Create user-friendly message
        if quality_ok:
            message = "Image quality is good"
        elif quality_issues:
            message = f"Quality issues: {', '.join(quality_issues)}"
        else:
            message = "Quality check completed"

        return {
            "status": status,
            "message": message,
            "quality": {
                "ok": quality_ok,
                "issues": quality_issues,
                "metrics": quality_metrics
            }
        }

    except Exception as e:
        logger.error(f"❌ Quality check failed: {e}")
        raise HTTPException(status_code=500, detail=f"Quality check failed: {str(e)}")


@app.post("/planogram/check")
async def check_planogram(request: dict):
    """
    Check shelf compliance against planogram expectations

    Body parameters:
    - scan_id: Scan identifier
    - store_id: Store identifier (e.g., 'SG001')
    - aisle: Aisle location (e.g., 'Cereals')
    - detections: List of detected products with SKUs and positions
    - planogram_data: Optional planogram layout (if not provided, uses defaults)

    Returns:
    - Compliance report with violations and recommendations
    """
    try:
        if planogram_checker is None:
            raise HTTPException(
                status_code=503,
                detail="Planogram checker not available (product catalog not loaded)"
            )

        scan_id = request.get('scan_id')
        store_id = request.get('store_id')
        aisle = request.get('aisle')
        detections = request.get('detections', [])
        planogram_data = request.get('planogram_data')

        logger.info(f"Checking planogram compliance for {scan_id} ({store_id}/{aisle})")

        # Run compliance check
        report = planogram_checker.check_compliance(
            detections=detections,
            store_id=store_id,
            aisle=aisle,
            planogram_data=planogram_data
        )

        logger.info(f"✅ Compliance check complete: {report['compliance_score']:.1f}% compliant")
        return report

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Planogram check failed: {e}")
        raise HTTPException(status_code=500, detail=f"Planogram check failed: {str(e)}")


def load_image(image_url: str) -> np.ndarray:
    """
    Load image from URL or local path
    
    Args:
        image_url: URL (http://, s3://) or local file path
        
    Returns:
        BGR image array or None if failed
    """
    try:
        if image_url.startswith('http://') or image_url.startswith('https://'):
            # Download from URL
            response = requests.get(image_url, timeout=10)
            response.raise_for_status()
            image_bytes = BytesIO(response.content)
            image_array = np.frombuffer(image_bytes.getvalue(), dtype=np.uint8)
            image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
            
        elif image_url.startswith('s3://'):
            # TODO: Add S3 support with boto3
            logger.warning("S3 URLs not yet supported, treating as local path")
            image_url = image_url.replace('s3://', '')
            image = cv2.imread(image_url)
            
        else:
            # Local file
            image = cv2.imread(image_url)
        
        if image is None:
            logger.error(f"Failed to decode image: {image_url}")
            return None
        
        return image
        
    except Exception as e:
        logger.error(f"Failed to load image from {image_url}: {e}")
        return None


def log_scan_metrics(scan_id: str, num_dets: int, latency: float, metrics: Dict):
    """Log per-scan metrics"""
    logger.info(
        f"METRICS | scan_id={scan_id} | "
        f"detections={num_dets} | "
        f"latency_ms={latency:.1f} | "
        f"conf_avg={metrics.get('confidence_avg', 0):.3f} | "
        f"conf_min={metrics.get('confidence_min', 0):.3f} | "
        f"conf_max={metrics.get('confidence_max', 0):.3f}"
    )


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("API_PORT", "8002"))
    host = os.getenv("API_HOST", "0.0.0.0")
    # Increase timeout for VLM processing (default is 60s)
    # Set to 180s (3 minutes) to allow for debugging 21 products with VLM
    uvicorn.run(app, host=host, port=port, timeout_keep_alive=180)
