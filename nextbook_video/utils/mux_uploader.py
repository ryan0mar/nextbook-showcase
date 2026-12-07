"""
Mux video uploader.

Uploads videos to Mux for hosting and streaming.
"""

import os
import json
import time
from pathlib import Path
from typing import Dict, Any
import mux_python
from mux_python.rest import ApiException
from rich.console import Console

console = Console()


class MuxUploader:
    """Upload videos to Mux."""
    
    def __init__(self):
        """Initialize Mux uploader with credentials from environment."""
        access_token_id = os.getenv("MUX_ACCESS_TOKEN_ID")
        secret_key = os.getenv("MUX_SECRET_KEY")
        
        if not access_token_id or not secret_key:
            raise ValueError(
                "MUX_ACCESS_TOKEN_ID and MUX_SECRET_KEY must be set in environment"
            )
        
        # Configure Mux API
        configuration = mux_python.Configuration()
        configuration.username = access_token_id
        configuration.password = secret_key
        
        self.assets_api = mux_python.AssetsApi(mux_python.ApiClient(configuration))
        self.uploads_api = mux_python.DirectUploadsApi(mux_python.ApiClient(configuration))
    
    def upload_video(
        self,
        video_path: Path,
        metadata: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Upload video to Mux using direct upload.
        
        Args:
            video_path: Path to video file
            metadata: Optional metadata (course_code, module_name, etc.)
            
        Returns:
            Dictionary with upload metadata (asset_id, playback_id, etc.)
        """
        if not video_path.exists():
            raise FileNotFoundError(f"Video file not found: {video_path}")
        
        console.print(f"[dim]Uploading {video_path.name} to Mux...[/dim]")
        
        metadata = metadata or {}
        
        try:
            # Create direct upload URL
            create_asset_request = mux_python.CreateAssetRequest(
                playback_policy=[mux_python.PlaybackPolicy.PUBLIC],
                mp4_support="standard",
            )
            
            create_upload_request = mux_python.CreateUploadRequest(
                new_asset_settings=create_asset_request,
                cors_origin="*",
                timeout=3600,  # 1 hour
            )
            
            upload_response = self.uploads_api.create_direct_upload(create_upload_request)
            upload_url = upload_response.data.url
            upload_id = upload_response.data.id
            
            console.print(f"[dim]Upload URL created: {upload_id}[/dim]")
            
            # Upload video file using requests
            import requests
            
            with open(video_path, "rb") as video_file:
                response = requests.put(
                    upload_url,
                    data=video_file,
                    headers={"Content-Type": "video/mp4"},
                )
                response.raise_for_status()
            
            console.print(f"[dim]Video uploaded, waiting for processing...[/dim]")
            
            # Wait for asset to be ready
            asset_id = None
            playback_id = None
            max_attempts = 60  # 5 minutes
            attempts = 0
            
            while attempts < max_attempts:
                time.sleep(5)
                attempts += 1
                
                try:
                    upload_status = self.uploads_api.get_direct_upload(upload_id)
                    
                    if upload_status.data.asset_id:
                        asset_id = upload_status.data.asset_id
                        
                        # Get asset details
                        asset = self.assets_api.get_asset(asset_id)
                        
                        if asset.data.status == "ready":
                            if asset.data.playback_ids:
                                playback_id = asset.data.playback_ids[0].id
                            break
                        elif asset.data.status == "errored":
                            raise Exception(f"Mux asset processing failed: {asset.data.errors}")
                    
                except ApiException as e:
                    console.print(f"[yellow]Checking status... (attempt {attempts}/{max_attempts})[/yellow]")
            
            if not asset_id or not playback_id:
                raise Exception("Video upload timed out or failed")
            
            result = {
                "upload_id": upload_id,
                "asset_id": asset_id,
                "playback_id": playback_id,
                "filename": video_path.name,
                "playback_url": f"https://stream.mux.com/{playback_id}.m3u8",
                "thumbnail_url": f"https://image.mux.com/{playback_id}/thumbnail.jpg",
                "status": "ready",
                **metadata,
            }
            
            console.print(f"[green]✓ Video uploaded successfully![/green]")
            console.print(f"[dim]Asset ID: {asset_id}[/dim]")
            console.print(f"[dim]Playback ID: {playback_id}[/dim]")
            
            return result
            
        except ApiException as e:
            console.print(f"[red]Mux API error: {e}[/red]")
            raise
        except Exception as e:
            console.print(f"[red]Upload error: {e}[/red]")
            raise
    
    def save_upload_metadata(
        self,
        metadata: Dict[str, Any],
        output_dir: Path
    ) -> None:
        """Save upload metadata to JSON file."""
        output_dir.mkdir(parents=True, exist_ok=True)
        
        metadata_path = output_dir / "mux_upload_metadata.json"
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
        
        console.print(f"[dim]Metadata saved to {metadata_path}[/dim]")

