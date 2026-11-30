# Model weights

`yolov8n.pt` is the retained model used by the deployed person detector. The script resolves it from this directory regardless of its working directory. `YOLO_MODEL_PATH` can select another file.

The weights were preserved without retraining during the server reorganization. Running the pipeline requires compatible Ultralytics/OpenCV packages and system FFmpeg; see [the detector](../prototypes/people_detection/README.md).

The repository does not define a project-wide license for this asset. Verify the model's applicable license and distribution terms before public redistribution.
