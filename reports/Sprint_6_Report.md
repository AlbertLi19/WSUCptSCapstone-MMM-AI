# Sprint 6 Report (October 31st to December 4th)
## [Sprint 6 Video](https://youtu.be/4FAZlt3mq7U)
## What's New (User Facing)
*	New GUI for the Image Segmentation and Analysis tabs
*	Minor bug fixes
*	Improved deployment of Windows executable

## Work Summary (Developer Facing)
After discussion with the client during the current and prior sprint, we identified the major issues remaining to be finished. We revamped the GUI for the Image Segmentation and Analysis tabs, did some minor bug fixing, and optimized the Windows executable.
## Unfinished Work
There is no unfinished work at this moment. Additional training can be done on the machine learning models, but no work is left on the application.

## Completed Issues/User Stories
* https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/issues/18
* https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/issues/27
* We have also included a live demo of the current application in the Sprint 6 YouTube video, demonstrating the new features. 
## Incomplete Issues/User Stories
There are no incomplete Issues or User Stories left

## Code Files for Review
Please review the following code files, which were actively developed during this sprint, for quality:
* [build-release.yml](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/.github/workflows/build-release.yml)
* [ci.yml](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/.github/workflows/ci.yml)
* [crack_encoder_resnet18.pt](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/models/crack_encoder_resnet18.pt)
* [crack_micronet_resnet50.pt](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/models/crack_micronet_resnet50.pt)
* [crack_unet.pt](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/models/crack_unet.pt)
* [database_handler.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/Databases/database_handler.py)
* [pdf_generator.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/analysis_scripts/pdf_generator.py)
* [popin_ml.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/analysis_scripts/popin_ml.py)
* [main_controller.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/controllers/main_controller.py)
* [analysis_diagnostics.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/utility/analysis_diagnostics.py)
* [app_paths.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/utility/app_paths.py)
* [download_handler.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/utility/download_handler.py)
* [about_view.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/views/about_view.py)
* [analysis_view.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/views/analysis_view.py)
* [crack_measurement_view.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/views/crack_measurement_view.py)
* [main_view.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/views/main_view.py)
* [segmentation_view.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/views/segmentation_view.py)
* [bundle_smoke_test.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/bundle_smoke_test.py)
* [main.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/app/main.py)
* [crack_measurement/gui.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/src/crack_measurement/gui.py)
* [test_analysis_charts.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/tests/test_analysis_charts.py)
* [test_analysis_layout.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/tests/test_analysis_layout.py)
* [test_analysis_worker.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/tests/test_analysis_worker.py)
* [test_crack_measurement.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/tests/test_crack_measurement.py)
* [test_crack_pipeline.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/tests/test_crack_pipeline.py)
* [test_session_reset.py](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/tests/test_session_reset.py)
* [SegmentationApp-Windows.spec](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/SegmentationApp-Windows.spec)
* [build.bat](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/build.bat)
* [requirements.txt](https://github.com/AlbertLi19/WSUCptSCapstone-MMM-AI/blob/main/requirements.txt)

## Retrospective Summary
Here's what went well: 
* Implementing the new GUI.
* Bug Fixing
* The new Windows executable
