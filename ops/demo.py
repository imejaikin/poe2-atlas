"""Container-only entry point. No XML selection or personal mode."""
import os
import uvicorn
from poe2_atlas.lab import app_factory

uvicorn.run(app_factory(telemetry=os.environ.get("ATLAS_TRACING")=="1"),
            host="0.0.0.0",port=8765,access_log=False,proxy_headers=False)
