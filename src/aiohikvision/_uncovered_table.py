"""The documented writes this library does not implement yet. Generated: do not edit by hand.

Read through :mod:`aiohikvision.uncovered`.
"""

from __future__ import annotations

from typing import Final

WRITES: Final[dict[str, dict[str, str]]] = {
    "/ISAPI/AccessControl/AcsEvent/StorageCfg": {"PUT": "Change how the access log is kept on the device."},
    "/ISAPI/AccessControl/Attendance/planTemplate/<TemplateNo>": {
        "PUT": "Change an attendance schedule template."
    },
    "/ISAPI/AccessControl/Attendance/weekPlan/<PlanNo>": {"PUT": "Change an attendance week."},
    "/ISAPI/AccessControl/CaptureIDInfo": {"POST": "Read an ID card held to the reader."},
    "/ISAPI/AccessControl/CardInfo/Modify": {"PUT": "Change a card of a person."},
    "/ISAPI/AccessControl/CardInfo/SetUp": {"PUT": "Add a card, or change the one that has its number."},
    "/ISAPI/AccessControl/CardOperations/cardParam": {
        "PUT": "Write the parameters of a CPU card held to the reader."
    },
    "/ISAPI/AccessControl/CardOperations/clearData": {
        "PUT": "Erase the data of the card held to the reader."
    },
    "/ISAPI/AccessControl/CardOperations/controlBlock": {
        "PUT": "Write the control block of a sector of an M1 card."
    },
    "/ISAPI/AccessControl/CardOperations/customData": {
        "PUT": "Write custom data on the card held to the reader."
    },
    "/ISAPI/AccessControl/CardOperations/customData/searchTask": {
        "POST": "Read the custom data of the card held to the reader."
    },
    "/ISAPI/AccessControl/CardOperations/dataBlock/<address>": {"PUT": "Write a data block of an M1 card."},
    "/ISAPI/AccessControl/CardOperations/dataBlock/control": {
        "PUT": "Add to, subtract from, copy or restore a data block of an M1 card."
    },
    "/ISAPI/AccessControl/CardOperations/dataTrans": {"PUT": "Pass raw commands to a CPU card."},
    "/ISAPI/AccessControl/CardOperations/encryption": {"PUT": "Encrypt a CPU card."},
    "/ISAPI/AccessControl/CardOperations/localIssueCfg": {"PUT": "Change the rules cards are issued by."},
    "/ISAPI/AccessControl/CardOperations/localIssueRequest": {"PUT": "Issue the card held to the reader."},
    "/ISAPI/AccessControl/CardOperations/protocol": {
        "PUT": "Choose the protocol the card reader speaks to a card."
    },
    "/ISAPI/AccessControl/CardOperations/sectionEncryption": {
        "PUT": "Set the keys of a sector of an M1 card."
    },
    "/ISAPI/AccessControl/CardOperations/verification": {"PUT": "Check the key of a sector of an M1 card."},
    "/ISAPI/AccessControl/CardVerificationRule": {"PUT": "Change how a card's number is checked."},
    "/ISAPI/AccessControl/ClearAntiSneak": {
        "PUT": "Forget who went in and out, so that anti-passback lets everyone pass again."
    },
    "/ISAPI/AccessControl/ClearAntiSneakCfg": {"PUT": "Clear the anti-passback settings."},
    "/ISAPI/AccessControl/ClearCardRecord": {
        "PUT": "Clear the passes an anti-passback server keeps for several controllers."
    },
    "/ISAPI/AccessControl/ClearEventCardLinkageCfg": {"PUT": "Clear every link between events and cards."},
    "/ISAPI/AccessControl/ClearGroupCfg": {"PUT": "Clear every group of people."},
    "/ISAPI/AccessControl/ClearPictureCfg": {"PUT": "Remove every picture the access controller keeps."},
    "/ISAPI/AccessControl/ClearPlansCfg": {"PUT": "Clear the schedules of doors, people and readers."},
    "/ISAPI/AccessControl/ClearSubmarineBack": {
        "PUT": "Clear the anti-passback settings across controllers."
    },
    "/ISAPI/AccessControl/Configuration/attendanceMode": {
        "PUT": "Change how attendance is taken (by hand, automatically)."
    },
    "/ISAPI/AccessControl/Configuration/IRCfg": {
        "PUT": "Change the infrared intrusion sensor of a turnstile."
    },
    "/ISAPI/AccessControl/Configuration/lockType": {
        "PUT": "Change whether a lock stays open or shut without power."
    },
    "/ISAPI/AccessControl/Configuration/safetyHelmetDetection": {
        "PUT": "Change the hard hat check at the door."
    },
    "/ISAPI/AccessControl/EventCardLinkageCfg/<ID>": {"PUT": "Change what an event or a card triggers."},
    "/ISAPI/AccessControl/EventOptimizationCfg": {"PUT": "Change whether repeated access events are merged."},
    "/ISAPI/AccessControl/FaceCompareCond": {"PUT": "Change the conditions a face is compared under."},
    "/ISAPI/AccessControl/FaceRecognizeMode": {"PUT": "Change the mode of face recognition."},
    "/ISAPI/AccessControl/FingerPrintModify": {"POST": "Change the settings of an enrolled fingerprint."},
    "/ISAPI/AccessControl/FingerPrintUploadAll": {"POST": "Read every fingerprint enrolled."},
    "/ISAPI/AccessControl/IDCardInfoEvent": {"POST": "Read the latest ID card events."},
    "/ISAPI/AccessControl/keyCfg/<ID>/attendance": {"PUT": "Change the attendance status a key stands for."},
    "/ISAPI/AccessControl/LogModeCfg": {"PUT": "Change how the access log is written."},
    "/ISAPI/AccessControl/M1CardEncryptCfg": {"PUT": "Change whether only encrypted M1 cards are accepted."},
    "/ISAPI/AccessControl/OfflineCapture/DataCollections": {"DELETE": "Remove everything captured offline."},
    "/ISAPI/AccessControl/OfflineCapture/DataCollections/<captureNo>": {
        "DELETE": "Remove one person captured offline."
    },
    "/ISAPI/AccessControl/OfflineCapture/DataCollections/downloadTask": {
        "POST": "Download what was captured offline."
    },
    "/ISAPI/AccessControl/OfflineCapture/DataCollections/searchTask": {
        "POST": "Search what was captured offline."
    },
    "/ISAPI/AccessControl/OfflineCapture/dataOutput": {"PUT": "Export what was captured offline."},
    "/ISAPI/AccessControl/OfflineCapture/InfoFileTemplateDownload": {
        "POST": "Download the template of the list of people to capture offline."
    },
    "/ISAPI/AccessControl/OfflineCapture/ruleInfo": {"PUT": "Change the rules of offline capture."},
    "/ISAPI/AccessControl/OSDPModify/<ID>": {"PUT": "Change the address of an OSDP card reader."},
    "/ISAPI/AccessControl/personInfoExtendName": {"PUT": "Change the names of the extra fields of a person."},
    "/ISAPI/AccessControl/PhoneDoorRightCfg/<ID>": {"PUT": "Change the doors a phone number may open."},
    "/ISAPI/AccessControl/ReaderAcrossHost": {
        "PUT": "Change the readers that share an anti-passback rule across controllers."
    },
    "/ISAPI/AccessControl/remoteControlPWCfg/door/<ID>": {
        "PUT": "Change the password that opens a door remotely."
    },
    "/ISAPI/AccessControl/remoteControlPWCheck/door/<ID>": {
        "PUT": "Check the password that opens a door remotely."
    },
    "/ISAPI/AccessControl/ServerDevice": {"PUT": "Change the address of the anti-passback server."},
    "/ISAPI/AccessControl/SmsRelativeParam": {"PUT": "Change the text messages that control the doors."},
    "/ISAPI/AccessControl/StartReaderInfo": {"PUT": "Change the reader an anti-passback route starts from."},
    "/ISAPI/AccessControl/SubmarineBack": {"PUT": "Change the anti-passback server."},
    "/ISAPI/AccessControl/SubmarineBackHostInfo/ConfigureNo/<ID>": {
        "PUT": "Change a controller of the anti-passback server."
    },
    "/ISAPI/AccessControl/SubmarineBackMode": {
        "PUT": "Change the mode and rule of anti-passback across controllers."
    },
    "/ISAPI/AccessControl/SubmarineBackReader/ConfigureNo/<ID>": {
        "PUT": "Change a reader of the anti-passback server."
    },
    "/ISAPI/AccessControl/userData": {"POST": "Import people and their rights from an encrypted file."},
    "/ISAPI/AccessControl/UserInfo/Modify": {"PUT": "Change a person."},
    "/ISAPI/AccessControl/UserInfo/Record": {"POST": "Add a person."},
    "/ISAPI/AccessControl/UserInfoDetail/Delete": {
        "PUT": "Remove people with their cards, fingerprints and rights."
    },
    "/ISAPI/AccessControl/Verification/ttsText": {
        "PUT": "Change what the device says when someone is let in or refused."
    },
    "/ISAPI/AccessControl/WiegandRuleCfg": {"PUT": "Change a custom Wiegand format."},
    "/ISAPI/ContentMgmt/channels/<ID>/cloudStorage": {
        "PUT": "Change all of the cloud storages of a channel at once."
    },
    "/ISAPI/ContentMgmt/channels/<ID>/cloudStorage/<ID>": {"PUT": "Change a cloud storage of a channel."},
    "/ISAPI/ContentMgmt/channels/<ID>/cloudStorage/test": {"POST": "Try a cloud storage."},
    "/ISAPI/ContentMgmt/download/toUSB": {"POST": "Copy recordings to a USB drive in the device."},
    "/ISAPI/ContentMgmt/fileUpload": {"PUT": "Change how a dock station uploads its files."},
    "/ISAPI/ContentMgmt/FlashStorage/remove/channels/<ID>": {
        "PUT": "Clear the people counts kept in the camera's memory."
    },
    "/ISAPI/ContentMgmt/InputProxy/channels": {
        "POST": "Add to the cameras a recorder relays.",
        "PUT": "Change all of the cameras a recorder relays at once.",
    },
    "/ISAPI/ContentMgmt/InputProxy/channels/<ID>": {
        "DELETE": "Remove a camera a recorder relays.",
        "PUT": "Change a camera a recorder relays.",
    },
    "/ISAPI/ContentMgmt/InputProxy/channels/<ID>/chanCtrl": {
        "PUT": "Change what a recorder may control on a camera it relays."
    },
    "/ISAPI/ContentMgmt/InputProxy/channels/<ID>/deviceInfo": {
        "PUT": "Change the name and number of a camera a recorder relays."
    },
    "/ISAPI/ContentMgmt/InputProxy/channels/<ID>/portMapParam": {
        "POST": "Ask whether a camera needs port mapping to be added."
    },
    "/ISAPI/ContentMgmt/InputProxy/channels/<ID>/video/overlays": {
        "PUT": "Change the texts over the picture of a camera a recorder relays."
    },
    "/ISAPI/ContentMgmt/InputProxy/channels/activate": {"PUT": "Activate new cameras from the recorder."},
    "/ISAPI/ContentMgmt/InputProxy/deviceInfo": {"POST": "Read who each camera of a recorder is."},
    "/ISAPI/ContentMgmt/InputProxy/sourceCapability": {
        "POST": "Read how many cameras of each kind a recorder takes."
    },
    "/ISAPI/ContentMgmt/IOProxy/inputs": {
        "POST": "Add to the alarm inputs of a recorder's cameras.",
        "PUT": "Change all of the alarm inputs of a recorder's cameras at once.",
    },
    "/ISAPI/ContentMgmt/IOProxy/inputs/<ID>": {
        "DELETE": "Remove an alarm input of a recorder's camera.",
        "PUT": "Change an alarm input of a recorder's camera.",
    },
    "/ISAPI/ContentMgmt/IOProxy/outputs": {
        "POST": "Add to the alarm outputs of a recorder's cameras.",
        "PUT": "Change all of the alarm outputs of a recorder's cameras at once.",
    },
    "/ISAPI/ContentMgmt/IOProxy/outputs/<ID>": {
        "DELETE": "Remove an alarm output of a recorder's camera.",
        "PUT": "Change an alarm output of a recorder's camera.",
    },
    "/ISAPI/ContentMgmt/logConfig": {"PUT": "Change how long the log is kept."},
    "/ISAPI/ContentMgmt/logSearch/dataPackage": {"POST": "Export the device's log."},
    "/ISAPI/ContentMgmt/police": {
        "POST": "Add to the officers of a dock station.",
        "PUT": "Change all of the officers of a dock station at once.",
    },
    "/ISAPI/ContentMgmt/police/<policeID>": {
        "DELETE": "Remove an officer of a dock station.",
        "PUT": "Change an officer of a dock station.",
    },
    "/ISAPI/ContentMgmt/policeUpload": {"PUT": "Change how officers are uploaded to a dock station."},
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels": {
        "PUT": "Change all of the PTZ channels of a recorder at once."
    },
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/<ID>": {"PUT": "Change a PTZ channel of a recorder."},
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/<ID>/patrols": {
        "DELETE": "Remove all of the patrols of a recorder's camera.",
        "POST": "Add to the patrols of a recorder's camera.",
        "PUT": "Change all of the patrols of a recorder's camera at once.",
    },
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/<ID>/patrols/<ID>": {
        "DELETE": "Remove a patrol of a recorder's camera.",
        "PUT": "Change a patrol of a recorder's camera.",
    },
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/<ID>/presets": {
        "DELETE": "Remove all of the presets of a recorder's camera.",
        "POST": "Add to the presets of a recorder's camera.",
    },
    "/ISAPI/ContentMgmt/record/control/centralStorageBackup": {
        "PUT": "Change the backup to a central storage."
    },
    "/ISAPI/ContentMgmt/record/control/cleanUp": {"POST": "Remove recordings."},
    "/ISAPI/ContentMgmt/record/control/manualRefresh/channels/<ID>": {
        "PUT": "Refresh the recording of a channel before it plays."
    },
    "/ISAPI/ContentMgmt/record/control/remark": {"PUT": "Write a remark on a recording."},
    "/ISAPI/ContentMgmt/record/storageMounts": {"PUT": "Change the folders recordings are kept in."},
    "/ISAPI/ContentMgmt/record/tracks": {"POST": "Add a recording schedule."},
    "/ISAPI/ContentMgmt/record/tracks/<ID>": {"DELETE": "Remove a recording schedule."},
    "/ISAPI/ContentMgmt/spare": {"PUT": "Change whether a recorder works or stands by for others."},
    "/ISAPI/ContentMgmt/spare/backup": {"POST": "Add a standby recorder."},
    "/ISAPI/ContentMgmt/spare/backup/<ID>": {
        "DELETE": "Remove a standby recorder.",
        "PUT": "Change a standby recorder.",
    },
    "/ISAPI/ContentMgmt/spare/master": {"POST": "Add a recorder the standby one watches."},
    "/ISAPI/ContentMgmt/spare/master/<ID>": {
        "DELETE": "Remove a recorder the standby one watches.",
        "PUT": "Change a recorder the standby one watches.",
    },
    "/ISAPI/ContentMgmt/storage": {"PUT": "Change how disks are used (by quota or by group)."},
    "/ISAPI/ContentMgmt/Storage/dataReconstruction": {"PUT": "Rebuild a disk array."},
    "/ISAPI/ContentMgmt/Storage/ExtraInfo": {"PUT": "Change what is stored besides the video."},
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>": {
        "PUT": "Change whether a disk is for recording, read only or redundant."
    },
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/BadSectorsTest/pause": {
        "PUT": "Pause the bad sector test of a disk."
    },
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/BadSectorsTest/resume": {
        "PUT": "Resume the bad sector test of a disk."
    },
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/BadSectorsTest/start": {"PUT": "Look for bad sectors on a disk."},
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/BadSectorsTest/stop": {"PUT": "Stop the bad sector test of a disk."},
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/encryptFormat": {"PUT": "Encrypt and format a disk."},
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/encryptVerfy": {"PUT": "Check the password of an encrypted disk."},
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/format": {"PUT": "Format a disk."},
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/logProTest": {"PUT": "Check a disk before it keeps the log."},
    "/ISAPI/ContentMgmt/storage/hdd/clearingSpace": {"PUT": "Change when the device makes room on its disk."},
    "/ISAPI/ContentMgmt/Storage/hdd/format": {"PUT": "Format every disk."},
    "/ISAPI/ContentMgmt/Storage/hdd/specifyHddFormat": {"PUT": "Format the disks given."},
    "/ISAPI/ContentMgmt/Storage/quota/<ID>": {"PUT": "Change how much of the disks a channel may fill."},
    "/ISAPI/ContentMgmt/Storage/ssd/<ID>/upgrade": {"POST": "Update the firmware of a solid state disk."},
    "/ISAPI/ContentMgmt/StreamingProxy/channels/<ID>/PictureByUrl": {
        "POST": "Take a picture of a recorder's camera and keep it at an address."
    },
    "/ISAPI/DisplayDev/Audio/outputs/channels": {
        "PUT": "Change all of the audio outputs of a video wall at once."
    },
    "/ISAPI/DisplayDev/Audio/outputs/channels/<ID>": {"PUT": "Change an audio output of a video wall."},
    "/ISAPI/DisplayDev/Auxiliary/ScreenServer/<ID>/loginCfg": {
        "DELETE": "Remove the account of a screen server.",
        "PUT": "Change the account of a screen server.",
    },
    "/ISAPI/DisplayDev/Auxiliary/ScreenServer/loginCfg": {"POST": "Add a screen server."},
    "/ISAPI/DisplayDev/Auxiliary/WallMCU/<ID>/wallConference/<ID>/cycle": {
        "PUT": "Change the rotation of a conference on a video wall."
    },
    "/ISAPI/DisplayDev/ScreenCtrl/closeAll": {"PUT": "Switch every screen off."},
    "/ISAPI/DisplayDev/ScreenCtrl/openAll": {"PUT": "Switch every screen on."},
    "/ISAPI/DisplayDev/Video/inputs/channels": {
        "PUT": "Change all of the signal sources of a video wall at once."
    },
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>": {"PUT": "Change a signal source of a video wall."},
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>/color": {"PUT": "Change the colours of a signal source."},
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>/cutOff": {"PUT": "Change how a signal source is cropped."},
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>/resolution": {
        "PUT": "Change the resolution of a signal source."
    },
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>/text": {
        "PUT": "Change all of the texts over a signal source at once."
    },
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>/text/<ID>": {"PUT": "Change a text over a signal source."},
    "/ISAPI/DisplayDev/Video/inputs/channels/resolution": {
        "POST": "Add to the custom resolutions of the signal sources.",
        "PUT": "Change all of the custom resolutions of the signal sources at once.",
    },
    "/ISAPI/DisplayDev/Video/inputs/channels/resolution/<ID>": {
        "DELETE": "Remove a custom resolution of a signal source.",
        "PUT": "Change a custom resolution of a signal source.",
    },
    "/ISAPI/DisplayDev/Video/outputs/channels": {
        "PUT": "Change all of the video outputs of a video wall at once."
    },
    "/ISAPI/DisplayDev/Video/outputs/channels/<ID>": {"PUT": "Change a video output of a video wall."},
    "/ISAPI/DisplayDev/Video/outputs/channels/<ID>/color": {"PUT": "Change the colours of a video output."},
    "/ISAPI/DisplayDev/Video/outputs/identify": {"PUT": "Show on each screen the number of its output."},
    "/ISAPI/DisplayDev/Video/streaming/channels": {
        "DELETE": "Remove all of the streams a video wall plays.",
        "PUT": "Change all of the streams a video wall plays at once.",
    },
    "/ISAPI/DisplayDev/Video/streaming/channels/<ID>": {
        "DELETE": "Remove a stream a video wall plays.",
        "PUT": "Change a stream a video wall plays.",
    },
    "/ISAPI/DisplayDev/VideoWall": {
        "DELETE": "Remove all of the video walls.",
        "POST": "Add to the video walls.",
        "PUT": "Change all of the video walls at once.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>": {"PUT": "Change a video wall."},
    "/ISAPI/DisplayDev/VideoWall/<ID>/baseMap": {
        "DELETE": "Remove all of the base map windows of a video wall.",
        "POST": "Add to the base map windows of a video wall.",
        "PUT": "Change all of the base map windows of a video wall at once.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/baseMap/<ID>": {
        "DELETE": "Remove a base map window of a video wall.",
        "PUT": "Change a base map window of a video wall.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/outputs": {"PUT": "Change all of the screens of a video wall at once."},
    "/ISAPI/DisplayDev/VideoWall/<ID>/outputs/<ID>": {
        "DELETE": "Remove the screen of an output of a video wall.",
        "PUT": "Change the screen of an output of a video wall.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/outputs/reset": {"PUT": "Unbind every screen of a video wall."},
    "/ISAPI/DisplayDev/VideoWall/<ID>/plan": {
        "DELETE": "Remove all of the plans of a video wall.",
        "POST": "Add to the plans of a video wall.",
        "PUT": "Change all of the plans of a video wall at once.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/plan/<ID>": {
        "DELETE": "Remove a plan of a video wall.",
        "PUT": "Change a plan of a video wall.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/plan/isRunning": {"PUT": "Read the plan a video wall runs."},
    "/ISAPI/DisplayDev/VideoWall/<ID>/scene": {
        "DELETE": "Remove all of the scenes of a video wall.",
        "POST": "Add to the scenes of a video wall.",
        "PUT": "Change all of the scenes of a video wall at once.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/scene/<ID>": {
        "DELETE": "Remove a scene of a video wall.",
        "PUT": "Change a scene of a video wall.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/scene/<ID>/activate": {"PUT": "Show a scene of a video wall."},
    "/ISAPI/DisplayDev/VideoWall/<ID>/scene/<ID>/sceneData": {"PUT": "Import a scene of a video wall."},
    "/ISAPI/DisplayDev/VideoWall/<ID>/virtualLED": {
        "DELETE": "Remove all of the virtual LED texts of a video wall.",
        "POST": "Add to the virtual LED texts of a video wall.",
        "PUT": "Change all of the virtual LED texts of a video wall at once.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows": {
        "POST": "Add to the windows of a video wall.",
        "PUT": "Change all of the windows of a video wall at once.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>": {
        "DELETE": "Remove a window of a video wall.",
        "PUT": "Change a window of a video wall.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/bottom": {
        "PUT": "Send a window of a video wall to the back."
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub": {
        "DELETE": "Remove all of the parts of a window of a video wall.",
        "PUT": "Change all of the parts of a window of a video wall at once.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>": {
        "PUT": "Change a part of a window of a video wall."
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/cycle": {
        "DELETE": "Remove the rotation of sources in a part of a window.",
        "PUT": "Change the rotation of sources in a part of a window.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/cycle/wallConference": {
        "DELETE": "Remove the rotation of a conference in a part of a window.",
        "PUT": "Change the rotation of a conference in a part of a window.",
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/decodeDelay": {
        "PUT": "Change the decoding delay of a part of a window."
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/osd": {
        "PUT": "Change the texts over a part of a window."
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/param": {
        "PUT": "Change how a part of a window is decoded."
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/playback": {
        "PUT": "Change the playback in a part of a window."
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/start": {
        "PUT": "Play a live source in a part of a window."
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/stop": {
        "PUT": "Stop the live source of a part of a window."
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/vcaDec": {
        "PUT": "Change whether a part of a window shows the rules of the detections."
    },
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/top": {
        "PUT": "Bring a window of a video wall to the front."
    },
    "/ISAPI/DisplayDev/VideoWall/baseMap": {
        "DELETE": "Remove all of the background pictures of the video walls.",
        "POST": "Add to the background pictures of the video walls.",
        "PUT": "Change all of the background pictures of the video walls at once.",
    },
    "/ISAPI/DisplayDev/VideoWall/baseMap/<ID>": {
        "DELETE": "Remove a background picture of the video walls.",
        "PUT": "Change a background picture of the video walls.",
    },
    "/ISAPI/DisplayDev/VideoWall/baseMap/<ID>/data": {
        "PUT": "Upload a background picture of the video walls."
    },
    "/ISAPI/DisplayDev/VideoWall/baseMap/circle": {
        "DELETE": "Remove all of the rotations of background pictures.",
        "POST": "Add to the rotations of background pictures.",
        "PUT": "Change all of the rotations of background pictures at once.",
    },
    "/ISAPI/DisplayDev/VideoWall/baseMap/circle/<ID>": {
        "DELETE": "Remove a rotation of background pictures.",
        "PUT": "Change a rotation of background pictures.",
    },
    "/ISAPI/Event/notification/httpHosts": {
        "DELETE": "Remove all of the servers events are posted to.",
        "POST": "Add to the servers events are posted to.",
    },
    "/ISAPI/Event/notification/httpHosts/<ID>": {"DELETE": "Remove a server events are posted to."},
    "/ISAPI/Event/notification/httpHosts/<ID>/test": {"POST": "Try a server events are posted to."},
    "/ISAPI/Event/notification/subscribeEvent/<ID>": {
        "PUT": "Change a subscription to the events of a device."
    },
    "/ISAPI/Event/notification/unSubscribeEvent": {"PUT": "End a subscription to the events of a device."},
    "/ISAPI/Event/schedules/dredgerDetection/<ID>/scene/<SID>": {
        "PUT": "Change when the dredger detection of a scene is armed."
    },
    "/ISAPI/Event/schedules/faceLib/<ID>/<FDID>": {
        "PUT": "Change when the alarm of a face library is armed."
    },
    "/ISAPI/Event/schedules/shipsFlowDetection/<ID>/scene/<SID>": {
        "PUT": "Change when the ship counting of a scene is armed."
    },
    "/ISAPI/Event/triggers/<ID>": {"DELETE": "Remove what an event triggers."},
    "/ISAPI/Event/triggers/<ID>/<FDID>": {"DELETE": "Remove what the alarm of a face library triggers."},
    "/ISAPI/Event/triggers/<ID>/notifications": {
        "DELETE": "Remove what an event triggers, action by action.",
        "PUT": "Change what an event triggers, action by action.",
    },
    "/ISAPI/Event/triggers/dredgerDetection/<ID>/scene/<SID>": {
        "PUT": "Change what the dredger detection of a scene triggers."
    },
    "/ISAPI/Event/triggers/notifications/AudioAlarm/customAudio": {"POST": "Upload a custom alarm sound."},
    "/ISAPI/Event/triggers/notifications/AudioAlarm/customAudioInfo": {
        "PUT": "Change the custom alarm sounds."
    },
    "/ISAPI/Event/triggers/notifications/whiteLightAlarm": {"PUT": "Change the light an event flashes."},
    "/ISAPI/Event/triggers/shipsFlowDetection/<ID>/scene/<SID>": {
        "PUT": "Change what the ship detection of a scene triggers."
    },
    "/ISAPI/Event/triggers/thermalCalibrationFileException": {
        "DELETE": "Remove what a wrong thermal calibration file triggers."
    },
    "/ISAPI/Image/channels/<ID>/capture": {"PUT": "Change how the camera takes pictures of vehicles."},
    "/ISAPI/Image/channels/<ID>/capture/color": {"PUT": "Change the colours of the pictures of vehicles."},
    "/ISAPI/Image/channels/<ID>/capture/gain": {"PUT": "Change the gain of the pictures of vehicles."},
    "/ISAPI/Image/channels/<ID>/capture/LPDE": {
        "PUT": "Change the plate enhancement of the pictures of vehicles."
    },
    "/ISAPI/Image/channels/<ID>/capture/noiseReduce2D": {
        "PUT": "Change the noise reduction of the pictures of vehicles."
    },
    "/ISAPI/Image/channels/<ID>/capture/plateContrast": {
        "PUT": "Change the plate contrast of the pictures of vehicles."
    },
    "/ISAPI/Image/channels/<ID>/capture/plateSaturation": {
        "PUT": "Change the plate saturation of the pictures of vehicles."
    },
    "/ISAPI/Image/channels/<ID>/capture/shadowHighlight": {
        "PUT": "Change the shadows and highlights of the pictures of vehicles."
    },
    "/ISAPI/Image/channels/<ID>/capture/shutter": {"PUT": "Change the shutter of the pictures of vehicles."},
    "/ISAPI/Image/channels/<ID>/dayNightGata": {
        "PUT": "Change how a traffic camera changes between day and night."
    },
    "/ISAPI/Image/channels/<ID>/DPC/correction": {"PUT": "Correct a dead pixel of the sensor."},
    "/ISAPI/Image/Channels/<ID>/icr": {"PUT": "Change the infrared filter of a traffic camera."},
    "/ISAPI/Image/Channels/<ID>/multishut": {"PUT": "Change the several shutters of a traffic camera."},
    "/ISAPI/Image/Channels/<ID>/record": {"PUT": "Change the picture of a traffic camera's video."},
    "/ISAPI/Image/Channels/<ID>/record/color": {"PUT": "Change the colours of a traffic camera's video."},
    "/ISAPI/Image/Channels/<ID>/record/gain": {"PUT": "Change the gain of a traffic camera's video."},
    "/ISAPI/Image/Channels/<ID>/record/noiseReduce2D": {
        "PUT": "Change the 2D noise reduction of a traffic camera's video."
    },
    "/ISAPI/Image/Channels/<ID>/record/noiseReduceExt": {
        "PUT": "Change the 3D noise reduction of a traffic camera's video."
    },
    "/ISAPI/Image/Channels/<ID>/record/shutter": {"PUT": "Change the shutter of a traffic camera's video."},
    "/ISAPI/Image/channels/<ID>/reset": {"PUT": "Reset the picture settings of a channel."},
    "/ISAPI/Image/channels/<ID>/restore": {"PUT": "Give a channel's picture its factory settings."},
    "/ISAPI/Image/channels/<ID>/sectionCtrl": {"PUT": "Change the picture settings by time of day."},
    "/ISAPI/Image/channels/<ID>/targetEnhancement": {
        "PUT": "Change the enhancement of the targets of a thermal picture."
    },
    "/ISAPI/Intelligent/analysisEngines": {
        "PUT": "Change all of the analysis engines of a recorder at once."
    },
    "/ISAPI/Intelligent/analysisEngines/<ID>": {"PUT": "Change what an analysis engine of a recorder does."},
    "/ISAPI/Intelligent/analysisEngines/<ID>/schedule": {
        "PUT": "Change when an analysis engine of a recorder changes its task."
    },
    "/ISAPI/Intelligent/channels/<ID>/AlgParam": {"PUT": "Change the algorithm library of a camera."},
    "/ISAPI/Intelligent/channels/<ID>/behaviorRule/<SID>": {
        "PUT": "Change all of the behaviour rules of a scene at once."
    },
    "/ISAPI/Intelligent/channels/<ID>/behaviorRule/<SID>/notifications": {
        "PUT": "Change what the behaviour rules of a scene trigger."
    },
    "/ISAPI/Intelligent/channels/<ID>/behaviorRule/<SID>/rule/<ID>": {
        "DELETE": "Remove a behaviour rule of a scene.",
        "PUT": "Change a behaviour rule of a scene.",
    },
    "/ISAPI/Intelligent/channels/<ID>/behaviorRule/<SID>/schedules": {
        "PUT": "Change when the behaviour rules of a scene are armed."
    },
    "/ISAPI/Intelligent/channels/<ID>/faceContrast/faceScore": {"PUT": "Change the face score of a channel."},
    "/ISAPI/Intelligent/channels/<ID>/faceRule/multiScene/<SID>": {"PUT": "Change the face rule of a scene."},
    "/ISAPI/Intelligent/channels/<ID>/intelliResource": {
        "PUT": "Change which analyses a channel has resources for."
    },
    "/ISAPI/Intelligent/channels/<ID>/intelliTrace": {
        "PUT": "Change all of the automatic tracking scenes of a channel at once."
    },
    "/ISAPI/Intelligent/channels/<ID>/intelliTrace/<SID>": {
        "DELETE": "Remove an automatic tracking scene of a channel.",
        "PUT": "Change an automatic tracking scene of a channel.",
    },
    "/ISAPI/Intelligent/channels/<ID>/intersectionAnalysis": {
        "PUT": "Change the rule that counts the traffic of a crossroads."
    },
    "/ISAPI/Intelligent/channels/<ID>/intersectionAnalysis/search": {
        "POST": "Search the traffic counted at a crossroads."
    },
    "/ISAPI/Intelligent/channels/<ID>/manualPersonArmingTrack": {"PUT": "Follow a person chosen by hand."},
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection": {
        "PUT": "Change the detection of faces, bodies and vehicles together."
    },
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/algParam": {
        "PUT": "Change the algorithm that detects faces, bodies and vehicles together."
    },
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/capturePicOverlap": {
        "PUT": "Change the texts over the pictures of faces, bodies and vehicles."
    },
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/capturePicture": {
        "PUT": "Change how pictures of faces, bodies and vehicles are taken."
    },
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/multiScene": {
        "PUT": "Change all of the scenes where faces, bodies and vehicles are detected at once."
    },
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/multiScene/<SID>": {
        "PUT": "Change a scene where faces, bodies and vehicles are detected."
    },
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/overlay": {
        "PUT": "Change the counts of faces, bodies and vehicles shown over the video."
    },
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/overlay/OSDReset": {
        "PUT": "Reset the counts of faces, bodies and vehicles shown over the video."
    },
    "/ISAPI/Intelligent/channels/<ID>/personArmingTrack": {
        "PUT": "Change the automatic following of a person."
    },
    "/ISAPI/Intelligent/channels/<ID>/personArmingTrack/advanceConfiguration": {
        "PUT": "Change the fine settings of the following of a person."
    },
    "/ISAPI/Intelligent/channels/<ID>/personQueueDetection/algParam": {
        "PUT": "Change the algorithm of the queue detection."
    },
    "/ISAPI/Intelligent/channels/<ID>/personQueueDetection/queueCountingFile": {
        "POST": "Export the people counted in the queues."
    },
    "/ISAPI/Intelligent/channels/<ID>/personQueueDetection/queueTimeFile": {
        "POST": "Export the waiting times of the queues."
    },
    "/ISAPI/Intelligent/channels/<ID>/personQueueDetection/rawDataFile": {
        "POST": "Export the raw data of the queues."
    },
    "/ISAPI/Intelligent/channels/<ID>/restoreAlgParam": {
        "PUT": "Give the algorithm library its factory settings."
    },
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection": {
        "PUT": "Change the hard hat detection of a channel."
    },
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection/advanceConfiguration": {
        "PUT": "Change the fine settings of the hard hat detection."
    },
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection/regions": {
        "PUT": "Change all of the areas of the hard hat detection at once."
    },
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection/regions/<ID>": {
        "PUT": "Change an area of the hard hat detection."
    },
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection/search": {
        "POST": "Search the hard hat events of a channel."
    },
    "/ISAPI/Intelligent/channels/<ID>/Shield": {
        "PUT": "Change all of the areas the detections ignore at once."
    },
    "/ISAPI/Intelligent/channels/<ID>/Shield/<ID>": {"PUT": "Change an area a detection ignores."},
    "/ISAPI/Intelligent/channels/<ID>/zoomRatio/<SID>/goto": {
        "PUT": "Set the best zoom of a behaviour scene."
    },
    "/ISAPI/Intelligent/faceContrast/faceScore": {"PUT": "Change the face score of the device."},
    "/ISAPI/Intelligent/faceTemperature/dataStatistics": {
        "POST": "Search the statistics of face temperatures."
    },
    "/ISAPI/Intelligent/FDLib": {"DELETE": "Remove every face library."},
    "/ISAPI/Intelligent/FDLib/<FDID>/data": {
        "DELETE": "Cancel the import or export of a face library.",
        "POST": "Import faces into a library.",
    },
    "/ISAPI/Intelligent/FDLib/<FDID>/importFrom/FDLibSource": {"PUT": "Copy a face library into another."},
    "/ISAPI/Intelligent/FDLib/<FDID>/picture/<PID>/imageData": {"POST": "Replace the picture of a face."},
    "/ISAPI/Intelligent/FDLib/<FDID>/picture/<PID>/occurrenceData": {
        "DELETE": "Forget how often each face of a library was seen."
    },
    "/ISAPI/Intelligent/FDLib/<FDID>/picture/<PID>/occurrenceData/<ID>": {
        "DELETE": "Forget one of the times a face was seen."
    },
    "/ISAPI/Intelligent/FDLib/asyncImportDatas": {"POST": "Import faces in the background."},
    "/ISAPI/Intelligent/FDLib/FCSearch/dataPackage": {"POST": "Export the recognised faces."},
    "/ISAPI/Intelligent/FDLib/manualModelingRangeTask": {
        "POST": "Model the faces of several libraries that have no model yet."
    },
    "/ISAPI/Intelligent/FDLib/modelingStatus": {"POST": "Search faces by whether they were modelled."},
    "/ISAPI/Intelligent/FDLib/modelingStatusRang": {
        "POST": "Read how many faces of the device were modelled."
    },
    "/ISAPI/Intelligent/HBDLib": {
        "DELETE": "Remove all of the human body libraries.",
        "POST": "Add to the human body libraries.",
        "PUT": "Change all of the human body libraries at once.",
    },
    "/ISAPI/Intelligent/HBDLib/<HBDID>": {"DELETE": "Remove a human body library."},
    "/ISAPI/Intelligent/HBDLib/<HBDID>/HBP/<HBPID>": {
        "DELETE": "Remove a body of a human body library.",
        "PUT": "Change a body of a human body library.",
    },
    "/ISAPI/Intelligent/HBDLib/extend": {"PUT": "Change the custom fields of the human body libraries."},
    "/ISAPI/Intelligent/HBDLib/HBDSearch": {"POST": "Search bodies in the human body libraries."},
    "/ISAPI/Intelligent/HBDLib/HBP/delete": {"PUT": "Remove bodies from a human body library."},
    "/ISAPI/Intelligent/HBDLib/HBPUploadData": {"POST": "Add a body to a human body library."},
    "/ISAPI/Intelligent/HBDLib/manualModeling/<HBDID>": {"POST": "Model the bodies of a library."},
    "/ISAPI/Intelligent/HBDLib/manualModelingRangeTask": {"POST": "Model the bodies of several libraries."},
    "/ISAPI/Intelligent/HBDLib/modelingStatus": {"POST": "Search bodies by whether they were modelled."},
    "/ISAPI/Intelligent/humanModel": {"POST": "Make the model of a body from a picture."},
    "/ISAPI/Intelligent/humanRecognition": {"POST": "Find the people in a picture."},
    "/ISAPI/Intelligent/humanRecognition/Search/channels": {
        "POST": "Search the people seen by every camera."
    },
    "/ISAPI/Intelligent/humanRecognition/Search/channels/<ID>": {
        "POST": "Search the people seen by a camera."
    },
    "/ISAPI/Intelligent/humanRecognition/searchByPic": {
        "DELETE": "Cancel a search of a person by picture.",
        "POST": "Start a search of a person by picture.",
    },
    "/ISAPI/Intelligent/humanRecognition/searchByPic/result": {
        "POST": "Read what a search of a person by picture found."
    },
    "/ISAPI/Intelligent/humanRecognition/searchByPic/sync": {
        "POST": "Search a person by picture, and wait for what it finds."
    },
    "/ISAPI/Intelligent/safetyHelmetDetection/search": {
        "POST": "Search the hard hat events of several channels."
    },
    "/ISAPI/ITC/carFeatureParam": {"PUT": "Change which features of a vehicle are recognised."},
    "/ISAPI/ITC/continueCap": {"PUT": "Take several pictures of vehicles in a row."},
    "/ISAPI/ITC/Entrance/entranceParam": {"PUT": "Change the entrance or exit a camera watches."},
    "/ISAPI/ITC/Entrance/lampCtrl": {"PUT": "Change the light of an entrance."},
    "/ISAPI/ITC/Entrance/VCL": {
        "DELETE": "Remove the plates of an entrance.",
        "POST": "Search the plates of an entrance.",
        "PUT": "Import the allowed and blocked plates of an entrance.",
    },
    "/ISAPI/ITC/Entrance/VCL/config": {
        "PUT": "Change how the allowed and blocked plates of an entrance are used."
    },
    "/ISAPI/ITC/Entrance/WizardDeviceInfo/<ID>": {"PUT": "Change the setup of an entrance's device."},
    "/ISAPI/ITC/Entrance/WizardFirstLogin/<ID>": {"PUT": "Change the first login of an entrance's setup."},
    "/ISAPI/ITC/EvidenceDictionary": {"PUT": "Change the words written on traffic evidence."},
    "/ISAPI/ITC/illegalDictionary": {"PUT": "Change the codes of the traffic violations."},
    "/ISAPI/ITC/illegalDictionary/reset": {
        "PUT": "Give the codes of the traffic violations their factory settings."
    },
    "/ISAPI/ITC/ITCSetUp": {"PUT": "Change where a traffic camera is mounted."},
    "/ISAPI/ITC/PlateRecognitionParam": {"PUT": "Change how number plates are recognised."},
    "/ISAPI/ITC/radarMeasurement": {"PUT": "Change the mode of the speed radar."},
    "/ISAPI/ITC/radarSetUp": {"PUT": "Change where the speed radar is mounted."},
    "/ISAPI/ITC/Snapshot/channels/<ID>/capResInfo": {
        "PUT": "Change the size and quality of a traffic camera's pictures."
    },
    "/ISAPI/ITC/trafficParam": {"PUT": "Change the traffic settings of a camera."},
    "/ISAPI/ITC/TriggerMode/plateRecognition/<ID>": {
        "PUT": "Change the plate recognition of a trigger mode."
    },
    "/ISAPI/ITC/TriggerMode/postHVT": {"PUT": "Change the trigger mode of a checkpoint with mixed lanes."},
    "/ISAPI/ITC/TriggerMode/postPRS": {"PUT": "Change the trigger mode of plate recognition."},
    "/ISAPI/ITC/TriggerMode/postRadar/param": {"PUT": "Change the radar of a trigger mode."},
    "/ISAPI/ITC/TriggerMode/postRadar/speed": {
        "PUT": "Change the speed measured by the radar of a trigger mode."
    },
    "/ISAPI/ITC/TriggerMode/postSideRadarSpeed": {"PUT": "Change the trigger mode of a side speed radar."},
    "/ISAPI/ITC/TriggerMode/postSingleIO": {"PUT": "Change the trigger mode of a checkpoint with one input."},
    "/ISAPI/ITC/TriggerMode/videoEpolice": {
        "PUT": "Change the trigger mode of the violations at a crossroads."
    },
    "/ISAPI/ITC/TriggerMode/videoMonitor": {"PUT": "Change the trigger mode of road surveillance."},
    "/ISAPI/ITC/uploadPic": {"PUT": "Upload a picture of a vehicle."},
    "/ISAPI/ITC/videoMark": {"PUT": "Change the watermark of a traffic camera's video."},
    "/ISAPI/MasterSlaveTracking/channels/<ID>/slaveCamera/<ID>": {
        "PUT": "Change the PTZ camera that follows what a panoramic one sees."
    },
    "/ISAPI/MasterSlaveTracking/channels/<ID>/slaveCamera/<ID>/tracking": {
        "PUT": "Change how a PTZ camera follows what a panoramic one sees."
    },
    "/ISAPI/MasterSlaveTracking/channels/<ID>/slaveCamera/<ID>/trackingRatio": {
        "PUT": "Change the zoom a PTZ camera follows with."
    },
    "/ISAPI/MasterSlaveTracking/linkedTracking": {"PUT": "Change the fine settings of the linked tracking."},
    "/ISAPI/Parking/channels/<ID>/LEDConfigurations": {
        "PUT": "Change the text on the LED screen of an entrance."
    },
    "/ISAPI/Parking/channels/<ID>/TMEVoiceConfiguration": {
        "DELETE": "Remove what an entrance announces.",
        "PUT": "Change what an entrance announces.",
    },
    "/ISAPI/Parking/channels/<ID>/voiceBroadcastInfo": {"PUT": "Change the voice prompts of an entrance."},
    "/ISAPI/Parking/channels/<ID>/VoiceFileList": {"DELETE": "Remove the sound files of an entrance."},
    "/ISAPI/PTZCtrl/channels/<ID>": {"PUT": "Change a PTZ channel."},
    "/ISAPI/PTZCtrl/channels/<ID>/gyroVerify": {"PUT": "Calibrate the gyroscope of a PTZ camera."},
    "/ISAPI/PTZCtrl/channels/<ID>/lensCorrection": {"PUT": "Correct the lens of a PTZ camera."},
    "/ISAPI/PTZCtrl/channels/<ID>/maxelevation": {"PUT": "Change how high a PTZ camera may tilt."},
    "/ISAPI/PTZCtrl/channels/<ID>/presets": {
        "DELETE": "Remove all of the presets of a PTZ camera.",
        "POST": "Add to the presets of a PTZ camera.",
    },
    "/ISAPI/PTZCtrl/channels/<ID>/PTZOSDDisplay": {
        "PUT": "Change what a PTZ camera shows over its video when it moves."
    },
    "/ISAPI/PTZCtrl/channels/<ID>/save": {"PUT": "Save where a PTZ camera points."},
    "/ISAPI/PTZCtrl/channels/<ID>/saveptzpoweroff": {
        "PUT": "Change whether a PTZ camera goes back where it was after a power cut."
    },
    "/ISAPI/PTZCtrl/channels/<ID>/zoomFocus": {"PUT": "Change the place a zoom module focuses on."},
    "/ISAPI/Publish/MaterialMgr/material/<ID>": {"PUT": "Change a file of the signage library."},
    "/ISAPI/Publish/MaterialMgr/material/<ID>/upload": {"PUT": "Upload a file of the signage library."},
    "/ISAPI/Publish/MaterialMgr/material/<ID>/uploadCancel": {
        "PUT": "Cancel the upload of a file of the signage library."
    },
    "/ISAPI/Publish/MaterialMgr/materialMoreSearch": {"POST": "Search the signage library."},
    "/ISAPI/Publish/orgMgr/organization/<ID>": {
        "DELETE": "Remove an organization of the signage system.",
        "PUT": "Change an organization of the signage system.",
    },
    "/ISAPI/Publish/orgMgr/organization/delBatch": {
        "PUT": "Remove several organizations of the signage system."
    },
    "/ISAPI/Publish/ProgramMgr/program": {"POST": "Add a signage program."},
    "/ISAPI/Publish/ProgramMgr/program/<ID>": {
        "DELETE": "Remove a signage program.",
        "PUT": "Change a signage program.",
    },
    "/ISAPI/Publish/ProgramMgr/program/<ID>/page": {"POST": "Add a page of a signage program."},
    "/ISAPI/Publish/ProgramMgr/program/<ID>/page/<ID>": {"DELETE": "Remove a page of a signage program."},
    "/ISAPI/Publish/ProgramMgr/program/<ID>/thumbnail/upload": {
        "PUT": "Upload the thumbnail of a signage program."
    },
    "/ISAPI/Publish/ProgramMgr/programBatchInfo": {
        "PUT": "Change all of the signage programs given at once."
    },
    "/ISAPI/Publish/ProgramMgr/programMoreSearch": {"POST": "Search the signage programs."},
    "/ISAPI/Publish/ScheduleMgr/playSchedule": {"POST": "Add a signage schedule."},
    "/ISAPI/Publish/ScheduleMgr/playSchedule/<ID>": {"DELETE": "Remove a signage schedule."},
    "/ISAPI/Publish/ScheduleMgr/playSchedule/batchDelete": {"PUT": "Remove several signage schedules."},
    "/ISAPI/Publish/ScheduleMgr/playSchedule/status": {
        "POST": "Read how far the release of a signage schedule is."
    },
    "/ISAPI/Publish/ScheduleMgr/playScheduleBatchInfo": {
        "PUT": "Change all of the signage schedules given at once."
    },
    "/ISAPI/Publish/ScheduleMgr/release": {"PUT": "Release signage schedules to the screens."},
    "/ISAPI/Publish/ScheduleMgr/release/cancel": {"PUT": "Cancel the release of a signage schedule."},
    "/ISAPI/Publish/ScheduleMgr/schedulePlan/<ID>/search": {
        "POST": "Search what a signage schedule releases."
    },
    "/ISAPI/Publish/ScheduleMgr/schedulePlanSearch": {"POST": "Search the signage schedules."},
    "/ISAPI/Publish/TerminalMgr/bindIPC/<ID>": {"PUT": "Change the camera of a signage screen."},
    "/ISAPI/Publish/TerminalMgr/inputPlanCfg": {"PUT": "Change when the signage screens change their input."},
    "/ISAPI/Publish/TerminalMgr/ntpServers": {"PUT": "Change the time server of the signage screens."},
    "/ISAPI/Publish/TerminalMgr/playInfo/Del": {"PUT": "Remove what the signage screens play."},
    "/ISAPI/Publish/TerminalMgr/publishServerAddr": {"PUT": "Change the server of the signage screens."},
    "/ISAPI/Publish/TerminalMgr/switchPlanCfg": {"PUT": "Change when the signage screens switch on and off."},
    "/ISAPI/Publish/TerminalMgr/terminals": {"POST": "Add a signage screen."},
    "/ISAPI/Publish/TerminalMgr/terminals/<ID>": {"PUT": "Change a signage screen."},
    "/ISAPI/Publish/TerminalMgr/terminals/<ID>/upgrade": {"PUT": "Update the firmware of a signage screen."},
    "/ISAPI/Publish/TerminalMgr/terminals/adbDebug/<ID>": {
        "PUT": "Change the debugging port of a signage screen."
    },
    "/ISAPI/Publish/TerminalMgr/terminals/adbDebug/batch": {
        "PUT": "Change the debugging port of several signage screens."
    },
    "/ISAPI/Publish/TerminalMgr/terminals/batchconfig": {
        "PUT": "Change the settings of several signage screens."
    },
    "/ISAPI/Publish/TerminalMgr/terminals/batchProgress": {
        "POST": "Read how far a release to several signage screens is."
    },
    "/ISAPI/Publish/TerminalMgr/terminals/batchUpgradeProgress": {
        "POST": "Read how far the update of several signage screens is."
    },
    "/ISAPI/Publish/TerminalMgr/terminals/config/<ID>": {"PUT": "Change the settings of a signage screen."},
    "/ISAPI/Publish/TerminalMgr/terminals/discovery": {
        "PUT": "Change whether the signage screens are discovered on the network."
    },
    "/ISAPI/Publish/TerminalMgr/terminals/resolution": {
        "PUT": "Change the resolution of the signage screens."
    },
    "/ISAPI/Publish/TerminalMgr/terminals/upgrade": {"POST": "Update the firmware of signage screens."},
    "/ISAPI/Publish/TerminalMgr/terminalsBatchInfo": {
        "PUT": "Change all of the signage screens given at once."
    },
    "/ISAPI/Publish/TerminalMgr/terminalSearch": {"POST": "Search the signage screens."},
    "/ISAPI/Publish/TerminalMgr/timeZone": {"PUT": "Change the time zone of the signage screens."},
    "/ISAPI/Publish/TerminalMgr/volumePlanCfg": {
        "PUT": "Change when the signage screens change their volume."
    },
    "/ISAPI/SDT/Face/captureSearch": {"POST": "Search the faces captured."},
    "/ISAPI/SDT/Face/pictureAnalysis": {"POST": "Find the faces in a picture and make their models."},
    "/ISAPI/SDT/Face/searchByPic": {
        "DELETE": "Cancel a search of a face by picture.",
        "POST": "Start a search of a face by picture.",
    },
    "/ISAPI/SDT/Face/searchByPic/result": {"POST": "Read what a search of a face by picture found."},
    "/ISAPI/SDT/HFPD": {"PUT": "Change the detection of people seen often."},
    "/ISAPI/SDT/HFPD/search/dataPackage": {"POST": "Export the alarms of people seen often."},
    "/ISAPI/SDT/HFPD/searchTask/eventRecordData": {"POST": "Search when a person seen often was seen."},
    "/ISAPI/SDT/HFPD/searchTask/result": {"POST": "Read what a search of people seen often found."},
    "/ISAPI/SDT/LFPD": {"PUT": "Change the detection of people seen rarely."},
    "/ISAPI/SDT/LFPD/search/dataPackage": {"POST": "Export the alarms of people seen rarely."},
    "/ISAPI/SDT/LFPD/searchTask/eventRecordData": {"POST": "Search when a person seen rarely was seen."},
    "/ISAPI/SDT/LFPD/searchTask/result": {"POST": "Read what a search of people seen rarely found."},
    "/ISAPI/SDT/LFPD/searchTask/result/recordData": {"POST": "Read each time a person seen rarely was seen."},
    "/ISAPI/SDT/Management/analysisResult/search": {
        "POST": "Search the past alarms of the behaviour analysis."
    },
    "/ISAPI/SDT/Management/EventSearch": {"POST": "Search the events the device keeps."},
    "/ISAPI/SDT/Management/IntelligentSearch": {"POST": "Search the recordings by what a detection saw."},
    "/ISAPI/SDT/Management/IntelligentSearch/export": {
        "POST": "Export what a search of the recordings found."
    },
    "/ISAPI/SDT/Management/IntelligentSearch/export/stop": {
        "PUT": "Stop the export of what a search of the recordings found."
    },
    "/ISAPI/SDT/Management/Task/<taskID>": {"DELETE": "Cancel a search task."},
    "/ISAPI/Security/adminAccesses": {
        "PUT": "Change all of the ports of HTTP, HTTPS, RTSP and the SDK at once."
    },
    "/ISAPI/Security/adminAccesses/<ID>": {"PUT": "Change the port of HTTP, HTTPS, RTSP or the SDK."},
    "/ISAPI/Security/advanced": {"PUT": "Change the advanced security settings."},
    "/ISAPI/Security/certificate/select/<functinName>": {"PUT": "Change which certificate a function uses."},
    "/ISAPI/Security/challenge": {"POST": "Read the random string an encrypted activation starts from."},
    "/ISAPI/Security/CommuMode": {"PUT": "Change the security level of the SDK's protocol."},
    "/ISAPI/Security/deviceCertificate": {"PUT": "Import a network certificate."},
    "/ISAPI/Security/deviceCertificate/certificateRevocation": {
        "PUT": "Change the alarm of a certificate about to expire."
    },
    "/ISAPI/Security/deviceCertificate/certificates/<ID>": {"DELETE": "Remove a network certificate."},
    "/ISAPI/Security/deviceCertificate/certificates/<ID>/recreate": {
        "PUT": "Make a network certificate again."
    },
    "/ISAPI/Security/deviceCertificate/certificates/recreate": {
        "PUT": "Make every faulty network certificate again."
    },
    "/ISAPI/Security/doubleVerification": {"PUT": "Change whether playback needs a second account."},
    "/ISAPI/Security/doubleVerification/users": {"POST": "Add an account that approves playback."},
    "/ISAPI/Security/doubleVerification/users/<ID>": {
        "DELETE": "Remove an account that approves playback.",
        "PUT": "Change an account that approves playback.",
    },
    "/ISAPI/Security/doubleVerification/UsersPermission/<ID>": {
        "PUT": "Change what an account that approves playback may do."
    },
    "/ISAPI/Security/email/parameter": {"PUT": "Change the address that recovers the password."},
    "/ISAPI/Security/emailCertification": {"PUT": "Reset the password with the code received by email."},
    "/ISAPI/Security/illegalLoginLock": {"PUT": "Change when failed logins lock an account or address out."},
    "/ISAPI/Security/loginLinkNum": {"PUT": "Change how many sessions may be open at once."},
    "/ISAPI/Security/questionConfiguration": {"PUT": "Change the questions that recover the password."},
    "/ISAPI/Security/RTSPCertificate": {"PUT": "Change how RTSP authenticates."},
    "/ISAPI/Security/serverCertificate/certificate": {
        "DELETE": "Remove the web certificate.",
        "POST": "Import a web certificate.",
        "PUT": "Upload a web certificate.",
    },
    "/ISAPI/Security/serverCertificate/certificates/<customID>": {"DELETE": "Remove a web certificate."},
    "/ISAPI/Security/serverCertificate/certSignReq": {
        "DELETE": "Remove a web certificate signing request.",
        "POST": "Make a web certificate signing request with its key.",
        "PUT": "Make a web certificate signing request.",
    },
    "/ISAPI/Security/serverCertificate/selfSignCert": {"PUT": "Make a self-signed web certificate."},
    "/ISAPI/Security/UserPermission": {"PUT": "Change all of the rights of the accounts at once."},
    "/ISAPI/Security/UserPermission/<ID>": {"PUT": "Change the rights of an account."},
    "/ISAPI/Security/UserPermission/<ID>/localPermission": {
        "PUT": "Change what an account may do at the device."
    },
    "/ISAPI/Security/UserPermission/<ID>/remotePermission": {
        "PUT": "Change what an account may do remotely."
    },
    "/ISAPI/Security/UserPermission/anonymouslogin": {"PUT": "Change what may be done without an account."},
    "/ISAPI/Security/users": {
        "DELETE": "Remove all of the accounts of the device.",
        "POST": "Add to the accounts of the device.",
        "PUT": "Change all of the accounts of the device at once.",
    },
    "/ISAPI/Security/users/<ID>": {
        "DELETE": "Remove an account of the device.",
        "PUT": "Change an account of the device.",
    },
    "/ISAPI/Security/users/search": {"POST": "Search the accounts of the device."},
    "/ISAPI/Security/webCertificate": {"PUT": "Change how the web page authenticates."},
    "/ISAPI/SecurityCP/AlarmInCfg/<ID>": {"PUT": "Change an alarm input of a panel."},
    "/ISAPI/SecurityCP/AlarmOutCfg": {"PUT": "Change all of the alarm outputs of a panel at once."},
    "/ISAPI/SecurityCP/AlarmOutCfg/<ID>": {"PUT": "Change an alarm output of a panel."},
    "/ISAPI/SecurityCP/BasicParam/audioInOutCfg": {"PUT": "Change the microphone and speaker of a panel."},
    "/ISAPI/SecurityCP/certificationStandard": {"PUT": "Change the certification standard a panel follows."},
    "/ISAPI/SecurityCP/Configuration/armSchedule": {"PUT": "Change when an alarm panel arms itself."},
    "/ISAPI/SecurityCP/Configuration/card/<ID>": {"DELETE": "Remove a card of an alarm panel."},
    "/ISAPI/SecurityCP/Configuration/curtainInfraredDetector/zone/<ID>": {
        "PUT": "Change the curtain detector of a zone."
    },
    "/ISAPI/SecurityCP/Configuration/deviceTime": {"PUT": "Change the timers of an alarm panel."},
    "/ISAPI/SecurityCP/Configuration/eventRecord/channels/<ID>": {
        "PUT": "Change what a camera records when a zone is in alarm."
    },
    "/ISAPI/SecurityCP/Configuration/faultCheckCfg": {"PUT": "Change which faults an alarm panel checks."},
    "/ISAPI/SecurityCP/Configuration/glassBreakDetector/zone/<ID>": {
        "PUT": "Change the glass break detector of a zone."
    },
    "/ISAPI/SecurityCP/Configuration/indoorDualTechnologyDetector/zone/<ID>": {
        "PUT": "Change the dual technology detector of a zone."
    },
    "/ISAPI/SecurityCP/Configuration/keypadFaultProcessCfg/<ID>": {
        "PUT": "Change what a keypad does at a fault."
    },
    "/ISAPI/SecurityCP/Configuration/magneticContact/zone/<ID>": {
        "PUT": "Change the magnetic contact of a zone."
    },
    "/ISAPI/SecurityCP/Configuration/messageSendARC": {
        "PUT": "Change what an alarm panel reports to a monitoring centre that listens."
    },
    "/ISAPI/SecurityCP/Configuration/messageSendCloud": {
        "PUT": "Change what an alarm panel notifies through Hik-Connect."
    },
    "/ISAPI/SecurityCP/Configuration/messageSendDirect": {
        "PUT": "Change what an alarm panel reports to a monitoring centre."
    },
    "/ISAPI/SecurityCP/Configuration/messageSendMail/<ID>": {
        "PUT": "Change an address an alarm panel writes to."
    },
    "/ISAPI/SecurityCP/Configuration/messageSendPhone/<ID>": {
        "PUT": "Change a phone an alarm panel calls or texts."
    },
    "/ISAPI/SecurityCP/Configuration/messageSendPhoneAnvanced/<ID>": {
        "PUT": "Change the fine settings of a phone an alarm panel calls."
    },
    "/ISAPI/SecurityCP/Configuration/muteVoicePlanCFG": {"PUT": "Change when an alarm panel is silent."},
    "/ISAPI/SecurityCP/Configuration/outputs": {"POST": "Read the relays of an alarm panel that match."},
    "/ISAPI/SecurityCP/Configuration/outputsModule": {
        "POST": "Search what makes the relays of an alarm panel switch."
    },
    "/ISAPI/SecurityCP/Configuration/outputsModule/<ID>": {
        "PUT": "Change what makes a relay of an alarm panel switch."
    },
    "/ISAPI/SecurityCP/Configuration/panicButton/zone/<ID>": {"PUT": "Change the panic button of a zone."},
    "/ISAPI/SecurityCP/Configuration/passiveInfraredDetector/zone/<ID>": {
        "PUT": "Change the infrared detector of a zone."
    },
    "/ISAPI/SecurityCP/Configuration/pircam/zone/<ID>": {
        "PUT": "Change the detector with a camera of a zone."
    },
    "/ISAPI/SecurityCP/Configuration/PSTNCfg/<ID>": {
        "PUT": "Change a number an alarm panel calls over the phone line."
    },
    "/ISAPI/SecurityCP/Configuration/publicSubSys/<ID>": {
        "PUT": "Change a public partition of an alarm panel."
    },
    "/ISAPI/SecurityCP/Configuration/registerMode": {
        "PUT": "Change how peripherals are enrolled on an alarm panel."
    },
    "/ISAPI/SecurityCP/Configuration/remoteCtrl/<ID>": {"DELETE": "Remove a key fob of an alarm panel."},
    "/ISAPI/SecurityCP/Configuration/signalStrengthDetection/mode": {
        "POST": "Start the signal strength test of an alarm panel.",
        "PUT": "Stop the signal strength test of an alarm panel.",
    },
    "/ISAPI/SecurityCP/Configuration/slimMagneticContact/zone/<ID>": {
        "PUT": "Change the slim magnetic contact of a zone."
    },
    "/ISAPI/SecurityCP/Configuration/users": {"POST": "Add a user of an alarm panel."},
    "/ISAPI/SecurityCP/Configuration/users/<ID>": {
        "DELETE": "Remove a user of an alarm panel.",
        "PUT": "Change a user of an alarm panel.",
    },
    "/ISAPI/SecurityCP/Configuration/videoLinkage/channels/<ID>": {"PUT": "Change the camera of a zone."},
    "/ISAPI/SecurityCP/Configuration/videoStrategy": {
        "PUT": "Change how long an alarm panel's cameras record."
    },
    "/ISAPI/SecurityCP/Configuration/wirelessSiren/<ID>/ctrl": {"PUT": "Test a siren of an alarm panel."},
    "/ISAPI/SecurityCP/Configuration/zoneAlarmTimeFilter": {
        "PUT": "Change for how long a zone's repeated alarms are ignored."
    },
    "/ISAPI/SecurityCP/control/oneKeyAlarm": {"PUT": "Raise a panic, fire or medical alarm."},
    "/ISAPI/SecurityCP/control/outputs": {"POST": "Switch several relays of an alarm panel."},
    "/ISAPI/SecurityCP/control/siren/<ID>": {"PUT": "Switch a siren of an alarm panel on or off."},
    "/ISAPI/SecurityCP/control/systemFault": {"PUT": "Acknowledge the faults of an alarm panel."},
    "/ISAPI/SecurityCP/ControlAlarmChan": {"PUT": "Arm or disarm a zone of an alarm host."},
    "/ISAPI/SecurityCP/FileExport/pircam": {"POST": "Export the pictures of the detectors with a camera."},
    "/ISAPI/SecurityCP/paceTest": {"PUT": "Change the walk test of an alarm panel."},
    "/ISAPI/SecurityCP/pircam/picture/channels/<ID>/mode": {
        "PUT": "Take a picture with a detector that has a camera."
    },
    "/ISAPI/SecurityCP/ReportCenterCfg/<ID>": {"PUT": "Change a report channel of an alarm host."},
    "/ISAPI/SecurityCP/SetAlarmHostOut": {"PUT": "Switch an output of an alarm host."},
    "/ISAPI/SecurityCP/status/systemFault": {"POST": "Read the faults of an alarm panel and its partitions."},
    "/ISAPI/SecurityCP/status/zones": {"POST": "Read the state of the zones that match."},
    "/ISAPI/SecurityCP/surroundEnvironmentCfg": {"PUT": "Change the surroundings an alarm host measures."},
    "/ISAPI/SecurityCP/sysAutoCheckTimeCfg": {"PUT": "Change when an alarm host checks its video and sound."},
    "/ISAPI/SecurityCP/sysCheckManually": {"PUT": "Check the video and sound of an alarm host now."},
    "/ISAPI/SecurityCP/videoBroadcast/customizeUpload": {
        "POST": "Upload a custom voice prompt of an alarm panel."
    },
    "/ISAPI/SecurityCP/videoFileUpload": {"POST": "Upload a sound file to an alarm host."},
    "/ISAPI/SecurityCP/voicePrompt": {"PUT": "Change the voice prompts of an alarm panel."},
    "/ISAPI/Smart/AudioDetection/channels/<ID>": {"PUT": "Change the sound detection of a channel."},
    "/ISAPI/Smart/FieldDetection/<ID>/regions": {
        "DELETE": "Remove all of the areas of the intrusion detection.",
        "POST": "Add to the areas of the intrusion detection.",
    },
    "/ISAPI/Smart/FieldDetection/<ID>/regions/<ID>": {"DELETE": "Remove an area of the intrusion detection."},
    "/ISAPI/Smart/imageROI/channels": {
        "PUT": "Change all of the regions of interest of the pictures at once."
    },
    "/ISAPI/Smart/imageROI/channels/<ID>": {
        "DELETE": "Remove the regions of interest of a channel's pictures.",
        "PUT": "Change the regions of interest of a channel's pictures.",
    },
    "/ISAPI/Smart/imageROI/channels/<ID>/regions": {
        "PUT": "Change all of the regions of interest of a channel's pictures at once."
    },
    "/ISAPI/Smart/imageROI/channels/<ID>/regions/<ID>": {
        "DELETE": "Remove a region of interest of a channel's pictures.",
        "PUT": "Change a region of interest of a channel's pictures.",
    },
    "/ISAPI/Smart/LineDetection/<ID>/lineItem": {
        "DELETE": "Remove all of the lines of the line crossing detection.",
        "POST": "Add to the lines of the line crossing detection.",
    },
    "/ISAPI/Smart/LineDetection/<ID>/lineItem/<ID>": {
        "DELETE": "Remove a line of the line crossing detection."
    },
    "/ISAPI/Smart/RadarChannels/<ID>/radarFieldDetection": {
        "PUT": "Change the intrusion detection of a radar."
    },
    "/ISAPI/Smart/RadarChannels/<ID>/radarFieldDetection/regions": {
        "PUT": "Change all of the areas of a radar's intrusion detection at once."
    },
    "/ISAPI/Smart/RadarChannels/<ID>/radarFieldDetection/regions/<regionID>": {
        "PUT": "Change an area of a radar's intrusion detection."
    },
    "/ISAPI/Smart/RadarChannels/<ID>/radarLineDetection": {
        "PUT": "Change the line crossing detection of a radar."
    },
    "/ISAPI/Smart/RadarChannels/<ID>/radarLineDetection/lineItems": {
        "PUT": "Change all of the lines of a radar's line crossing detection at once."
    },
    "/ISAPI/Smart/RadarChannels/<ID>/radarLineDetection/lineItems/<lineID>": {
        "PUT": "Change a line of a radar's line crossing detection."
    },
    "/ISAPI/Smart/ROI/channels/<ID>": {"DELETE": "Remove all of the regions of interest of a stream."},
    "/ISAPI/Smart/ROI/channels/<ID>/regions/<ID>": {"DELETE": "Remove a region of interest of a stream."},
    "/ISAPI/Smart/storageDetection/rwlock": {"PUT": "Change whether a camera's memory card is locked."},
    "/ISAPI/Snapshot/channels": {"PUT": "Change all of the pictures taken on a schedule at once."},
    "/ISAPI/Snapshot/channels/<ID>": {"PUT": "Change when a channel takes pictures on a schedule."},
    "/ISAPI/Streaming/channels": {
        "DELETE": "Remove all of the streams of the device.",
        "POST": "Add to the streams of the device.",
    },
    "/ISAPI/Streaming/channels/<ID>": {"DELETE": "Remove a stream of the device."},
    "/ISAPI/Streaming/channels/<ID>/metadata": {"PUT": "Change the metadata of a stream."},
    "/ISAPI/Streaming/channels/<ID>/Metadata/<type>": {"PUT": "Change a kind of metadata of a stream."},
    "/ISAPI/Streaming/channels/<ID>/metadata/subscribeType": {
        "POST": "Subscribe to the metadata of a stream."
    },
    "/ISAPI/Streaming/channels/<ID>/regionClip": {"PUT": "Change the part of the picture a stream shows."},
    "/ISAPI/Streaming/channels/<ID>/smartOverlap": {
        "PUT": "Change whether a stream draws the rules of the detections."
    },
    "/ISAPI/Streaming/encryption": {"PUT": "Change whether the streams are encrypted."},
    "/ISAPI/Streaming/encryption/secretKey": {"PUT": "Change the key the streams are encrypted with."},
    "/ISAPI/System/activate": {"PUT": "Activate a new device with its first password."},
    "/ISAPI/System/Audio/AudioIn": {"PUT": "Change all of the microphones of the device at once."},
    "/ISAPI/System/autoSwitch": {"PUT": "Change when the device switches itself on and off."},
    "/ISAPI/System/Bluetooth/ibeaconParam": {"PUT": "Change the Bluetooth beacon of the device."},
    "/ISAPI/System/Board/<ID>/config": {"PUT": "Change a board of the device."},
    "/ISAPI/System/Board/config": {"PUT": "Change all of the boards of the device at once."},
    "/ISAPI/System/channels/<ID>/vibrationDetection": {"PUT": "Change the vibration detection of a channel."},
    "/ISAPI/System/diagnosedData/parameter": {"PUT": "Change what a diagnosis exports."},
    "/ISAPI/System/diagnosedData/server": {"PUT": "Change the server a diagnosis is sent to."},
    "/ISAPI/System/diagnosedData/server/test": {"POST": "Try the server a diagnosis is sent to."},
    "/ISAPI/System/diagnosis": {"POST": "Diagnose the device."},
    "/ISAPI/System/discoveryMode": {"PUT": "Change whether the device is discovered on the network."},
    "/ISAPI/System/exportLogToUSB/mode": {"PUT": "Change whether the log is written to a USB drive."},
    "/ISAPI/System/exportUSBLog": {"PUT": "Export the log of a USB drive."},
    "/ISAPI/System/factoryReset": {"PUT": "Give the device its factory settings."},
    "/ISAPI/System/fileExport": {"POST": "Export files of the device."},
    "/ISAPI/System/GPSCalibratation/channels/<ID>/points": {
        "DELETE": "Remove all of the GPS calibration points of a channel.",
        "PUT": "Change all of the GPS calibration points of a channel at once.",
    },
    "/ISAPI/System/GPSCalibratation/channels/<ID>/points/<PID>": {
        "DELETE": "Remove a GPS calibration point of a channel.",
        "PUT": "Change a GPS calibration point of a channel.",
    },
    "/ISAPI/System/GPSPTZCalibratation/channels/<ID>/calibratation": {
        "PUT": "Calibrate a PTZ camera by GPS."
    },
    "/ISAPI/System/GPSVerification/channels/<ID>/display": {
        "PUT": "Change whether the GPS check is shown over the video."
    },
    "/ISAPI/System/GPSVerification/channels/<ID>/points": {
        "DELETE": "Remove all of the GPS check points of a channel.",
        "POST": "Add to the GPS check points of a channel.",
        "PUT": "Change all of the GPS check points of a channel at once.",
    },
    "/ISAPI/System/GPSVerification/channels/<ID>/points/<ID>": {
        "DELETE": "Remove a GPS check point of a channel.",
        "PUT": "Change a GPS check point of a channel.",
    },
    "/ISAPI/System/guardAgainstTheft": {"PUT": "Change the theft alarm of the device."},
    "/ISAPI/System/installationAngleCalibration/channels/<ID>": {
        "PUT": "Calibrate the angle the camera is mounted at."
    },
    "/ISAPI/System/IO/outputs/<ID>": {"PUT": "Change the name and resting state of an alarm output."},
    "/ISAPI/System/IO/softInputs/<ID>": {"PUT": "Change a virtual alarm input."},
    "/ISAPI/System/IOT/channelConfig": {"PUT": "Import the list of sensors a recorder relays."},
    "/ISAPI/System/IOT/channels": {"POST": "Add a sensor a recorder relays."},
    "/ISAPI/System/IOT/channels/<ID>": {
        "DELETE": "Remove a sensor a recorder relays.",
        "PUT": "Change a sensor a recorder relays.",
    },
    "/ISAPI/System/IOT/channels/<ID>/<EventType>": {"PUT": "Change an alarm of a sensor a recorder relays."},
    "/ISAPI/System/IOT/channels/<ID>/all": {"DELETE": "Remove a sensor a recorder relays with its channels."},
    "/ISAPI/System/IOT/channels/<ID>/basicParam": {"PUT": "Change the name of a sensor a recorder relays."},
    "/ISAPI/System/IOT/channels/<ID>/OSD": {"PUT": "Change what a sensor shows over the video."},
    "/ISAPI/System/IOT/linkageChannels": {"POST": "Read which cameras an event of a sensor is linked to."},
    "/ISAPI/System/keypadLock/config": {"PUT": "Change whether the keys of the device are locked."},
    "/ISAPI/System/laserOpticalAxis": {"PUT": "Change the laser light of a camera."},
    "/ISAPI/System/laserOpticalAxis/goto": {"PUT": "Move the laser light of a camera."},
    "/ISAPI/System/logServer/test": {"POST": "Try the server the log is sent to."},
    "/ISAPI/System/moduleLock/config": {"PUT": "Change when a module of the device is locked."},
    "/ISAPI/System/moduleLock/unlockModule": {"PUT": "Unlock a module of the device."},
    "/ISAPI/System/Network/adaption": {"PUT": "Change whether the bit rate adapts to the network."},
    "/ISAPI/System/Network/Bond/<ID>": {"PUT": "Change how network ports work together."},
    "/ISAPI/System/Network/channels/<ID>/buletooth/status": {"PUT": "Change whether Bluetooth is on."},
    "/ISAPI/System/Network/DDNS": {"PUT": "Change all of the dynamic DNS services at once."},
    "/ISAPI/System/Network/DDNS/<ID>": {"PUT": "Change a dynamic DNS service."},
    "/ISAPI/System/Network/Ehome": {"PUT": "Change the ISUP (EHome) server the device connects to."},
    "/ISAPI/System/Network/EZVIZ": {"PUT": "Change whether the device connects to Hik-Connect."},
    "/ISAPI/System/Network/EZVIZ/secretKey": {"PUT": "Change the verification code of Hik-Connect."},
    "/ISAPI/System/Network/EZVIZ/unbind": {"PUT": "Unbind the device from its Hik-Connect account."},
    "/ISAPI/System/Network/ftp": {"PUT": "Change all of the FTP servers pictures are sent to at once."},
    "/ISAPI/System/Network/ftp/<ID>": {"PUT": "Change an FTP server pictures are sent to."},
    "/ISAPI/System/Network/ftp/test": {"POST": "Try an FTP server."},
    "/ISAPI/System/Network/interfaces/<ID>/discovery": {
        "PUT": "Change whether a network port is discovered."
    },
    "/ISAPI/System/Network/interfaces/<ID>/dynamicHostName": {
        "PUT": "Change the dynamic host name of a network port."
    },
    "/ISAPI/System/Network/interfaces/<ID>/ieee802.1x": {
        "PUT": "Change the 802.1X access of a network port."
    },
    "/ISAPI/System/Network/interfaces/<ID>/ipAddress": {"PUT": "Change the address of a network port."},
    "/ISAPI/System/Network/interfaces/<ID>/link": {"PUT": "Change the speed and MTU of a network port."},
    "/ISAPI/System/Network/interfaces/<ID>/NetworkMode": {
        "PUT": "Change the working mode of a network port."
    },
    "/ISAPI/System/Network/interfaces/<ID>/wireless": {"PUT": "Change the Wi-Fi the device joins."},
    "/ISAPI/System/Network/interfaces/<ID>/wirelessServer": {
        "PUT": "Change the Wi-Fi hotspot of the device."
    },
    "/ISAPI/System/Network/interfaces/<ID>/wirelessServerStatus": {
        "PUT": "Change whether the Wi-Fi hotspot is on."
    },
    "/ISAPI/System/Network/interfaces/<ID>/wirelessStatus": {"PUT": "Change whether Wi-Fi is on."},
    "/ISAPI/System/Network/interfaces/<ID>/WPS": {"PUT": "Change how WPS joins a Wi-Fi network."},
    "/ISAPI/System/Network/interfaces/<ID>/WPS/AutoConnect": {
        "PUT": "Join a Wi-Fi network with the WPS button."
    },
    "/ISAPI/System/Network/interfaces/<ID>/WPS/devicePinCodeUpdate": {"PUT": "Make a new WPS PIN."},
    "/ISAPI/System/Network/ipFilter": {"PUT": "Change which addresses may reach the device."},
    "/ISAPI/System/Network/MACFilter": {"PUT": "Change which MAC addresses may reach the device."},
    "/ISAPI/System/Network/mailing": {"PUT": "Change all of the emails the device sends at once."},
    "/ISAPI/System/Network/mailing/<ID>": {"PUT": "Change an email the device sends."},
    "/ISAPI/System/Network/mailing/test": {"POST": "Send a test email."},
    "/ISAPI/System/Network/pingtest": {"POST": "Ping an address from the device."},
    "/ISAPI/System/Network/POE": {"PUT": "Change the PoE ports of a recorder or switch."},
    "/ISAPI/System/Network/SIP/<ID>/SIPInfo": {"PUT": "Change the SIP account of the device."},
    "/ISAPI/System/Network/SIP/<ID>/SIPInfo/multiInfo": {
        "PUT": "Change all of the SIP servers of the device at once."
    },
    "/ISAPI/System/Network/SIP/voiceTalkCtrl/<ID>": {"PUT": "Change how the device calls over SIP."},
    "/ISAPI/System/Network/SNMP": {"PUT": "Change the SNMP service."},
    "/ISAPI/System/Network/SNMP/advanced": {"PUT": "Change the SNMP v3 service."},
    "/ISAPI/System/Network/SNMP/advanced/trapReceivers": {
        "DELETE": "Remove all of the addresses SNMP v3 alerts go to.",
        "POST": "Add to the addresses SNMP v3 alerts go to.",
        "PUT": "Change all of the addresses SNMP v3 alerts go to at once.",
    },
    "/ISAPI/System/Network/SNMP/advanced/trapReceivers/<ID>": {
        "DELETE": "Remove an address SNMP v3 alerts go to.",
        "PUT": "Change an address SNMP v3 alerts go to.",
    },
    "/ISAPI/System/Network/ssh": {"PUT": "Change whether SSH is on."},
    "/ISAPI/System/Network/StaticRoute": {
        "DELETE": "Remove the static routes.",
        "PUT": "Change the static routes.",
    },
    "/ISAPI/System/Network/telnetd": {"PUT": "Change whether Telnet is on."},
    "/ISAPI/System/Network/UPnP": {"PUT": "Change whether the device opens its ports on the router (UPnP)."},
    "/ISAPI/System/Network/UPnP/ports": {
        "PUT": "Change all of the ports opened on the router (UPnP) at once."
    },
    "/ISAPI/System/Network/UPnP/ports/<ID>": {"PUT": "Change a port opened on the router (UPnP)."},
    "/ISAPI/System/Network/verificationCodeCheck": {"POST": "Check the encryption key or verification code."},
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>": {"PUT": "Change the mobile network connection."},
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/dial": {
        "PUT": "Connect to the mobile network, or disconnect."
    },
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/dialstatus": {
        "PUT": "Change whether the mobile network is connected."
    },
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/keepAlive": {
        "PUT": "Change how the mobile network connection is kept alive."
    },
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/keepAlive/test": {
        "POST": "Try how the mobile network connection is kept alive."
    },
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/messageConfig": {
        "PUT": "Change the text messages of the mobile network."
    },
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/messageConfig/WhiteList": {
        "PUT": "Change all of the numbers that may command the device by text message at once."
    },
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/messageConfig/WhiteList/<ID>": {
        "PUT": "Change a number that may command the device by text message."
    },
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/schedule": {
        "PUT": "Change when the mobile network connects."
    },
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/trafficMonitor": {
        "PUT": "Change the data limit of the mobile network."
    },
    "/ISAPI/System/onlineUpgrade/deviceParameter": {"PUT": "Change how the device updates itself online."},
    "/ISAPI/System/onlineUpgrade/downloadPackage": {
        "DELETE": "Cancel the download of a firmware update.",
        "PUT": "Download a firmware update to the device.",
    },
    "/ISAPI/System/onlineUpgrade/downloadPackage/pause": {"PUT": "Pause the download of a firmware update."},
    "/ISAPI/System/onlineUpgrade/downloadPackage/resume": {
        "PUT": "Resume the download of a firmware update."
    },
    "/ISAPI/System/onlineUpgrade/ignoreCurrentVersion": {"PUT": "Skip a firmware update."},
    "/ISAPI/System/onlineUpgrade/upgradeWithoutDownload": {
        "PUT": "Install the firmware update the device downloaded."
    },
    "/ISAPI/System/PictureServer": {"PUT": "Change the server pictures are stored on."},
    "/ISAPI/System/Serial/authentication": {"PUT": "Change whether the serial console asks for a password."},
    "/ISAPI/System/Serial/ports/<ID>": {"PUT": "Change a serial port."},
    "/ISAPI/System/Serial/ports/command": {"PUT": "Send a command to a serial port."},
    "/ISAPI/System/serialLogCfg": {"PUT": "Change where the log of the serial port goes."},
    "/ISAPI/System/shutdown": {"PUT": "Switch the device off."},
    "/ISAPI/System/Software/channels/<ID>": {"PUT": "Change a software service of a channel."},
    "/ISAPI/System/SSDFileSystem/format": {"PUT": "Format the solid state disk."},
    "/ISAPI/System/SSDFileSystem/upgrade": {"PUT": "Upgrade the file system of the solid state disk."},
    "/ISAPI/System/syncSignalOutput/<ID>": {"PUT": "Change the signal that synchronizes an external light."},
    "/ISAPI/System/time/localTime": {"PUT": "Change the local time of the device."},
    "/ISAPI/System/time/ntpServers": {
        "DELETE": "Remove all of the time servers.",
        "POST": "Add to the time servers.",
    },
    "/ISAPI/System/time/ntpServers/<ID>": {"DELETE": "Remove a time server."},
    "/ISAPI/System/time/ntpServers/test": {"POST": "Try a time server."},
    "/ISAPI/System/time/timeType": {"PUT": "Change how the device writes the time."},
    "/ISAPI/System/unitConfig": {"PUT": "Change the units of temperature and distance."},
    "/ISAPI/System/usb": {"PUT": "Change whether the USB port is on."},
    "/ISAPI/System/userLock/config": {"PUT": "Change when an address is locked out."},
    "/ISAPI/System/userLock/unlockUser": {"PUT": "Unlock an address locked out."},
    "/ISAPI/System/Video/inputs/channels": {"POST": "Read the video inputs that match."},
    "/ISAPI/System/Video/inputs/channels/<ID>": {
        "POST": "Read a video input that matches.",
        "PUT": "Change the name and video standard of a video input.",
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/counting/posInfoOverlay": {
        "PUT": "Change whether people counts are shown over the video."
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/heatMap/regions": {
        "DELETE": "Remove all of the areas of the heat map.",
        "POST": "Add to the areas of the heat map.",
        "PUT": "Change all of the areas of the heat map at once.",
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/heatMap/regions/<ID>": {
        "DELETE": "Remove an area of the heat map.",
        "PUT": "Change an area of the heat map.",
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/motionDetection/layout": {
        "PUT": "Change where motion is detected."
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/motionDetection/layout/gridLayout": {
        "PUT": "Change the grid where motion is detected."
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/overlays/BatteryPowerOverlay": {
        "PUT": "Change whether the battery level is shown over the video."
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/overlays/channelNameOverlay": {
        "PUT": "Change the channel's name over the video."
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/overlays/dateTimeOverlay": {
        "PUT": "Change the date and time over the video."
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/overlays/text": {
        "DELETE": "Remove all of the texts over the video.",
        "POST": "Add to the texts over the video.",
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/overlays/text/<ID>": {
        "DELETE": "Remove a text over the video."
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/picInfoOverlap": {
        "PUT": "Change the texts over the pictures a camera takes."
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/privacyMask/regions": {
        "DELETE": "Remove all of the privacy masks of a channel.",
        "POST": "Add to the privacy masks of a channel.",
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/privacyMask/regions/<ID>": {
        "DELETE": "Remove a privacy mask of a channel."
    },
    "/ISAPI/System/Video/inputs/channels/<ID>/VCAResource": {
        "PUT": "Change which kind of analysis a channel runs."
    },
    "/ISAPI/System/Video/inputs/channels/counting/collection": {
        "POST": "Send again the people counts that were missed."
    },
    "/ISAPI/System/Video/inputs/channels/counting/search": {
        "POST": "Search the people counts of every channel."
    },
    "/ISAPI/System/Video/inputs/channels/heatMap/collection": {
        "POST": "Send again the heat map data that was missed."
    },
    "/ISAPI/System/Video/inputs/OSDLanguage": {"PUT": "Change the language of the texts over the video."},
    "/ISAPI/System/Video/outputs/channels/<ID>": {"PUT": "Change a video output of the device."},
    "/ISAPI/System/Video/outputs/PreviewSwitch": {
        "PUT": "Change how the live view of a recorder's screen rotates."
    },
    "/ISAPI/System/wiresharkToUSB/mode": {
        "PUT": "Change whether network packets are captured to a USB drive."
    },
    "/ISAPI/System/workingstatus/chanStatus": {"POST": "Read the state of a channel."},
    "/ISAPI/System/workingstatus/hdStatus": {"POST": "Read the state of a disk."},
    "/ISAPI/System/zeroBiasCalibration/channels/<ID>": {"PUT": "Calibrate the accelerometer."},
    "/ISAPI/Thermal/channels/<ID>/clickToThermometry/initialization": {
        "PUT": "Start measuring the temperature of a point clicked."
    },
    "/ISAPI/Thermal/channels/<ID>/clickToThermometry/rules/<ID>": {
        "PUT": "Change a point clicked to measure its temperature."
    },
    "/ISAPI/Thermal/channels/<ID>/Correction": {"PUT": "Correct the thermal picture now."},
    "/ISAPI/Thermal/channels/<ID>/CorrectionParam": {"PUT": "Change the correction of the temperatures."},
    "/ISAPI/Thermal/channels/<ID>/CorrectionParam/import": {
        "PUT": "Import the correction of the temperatures."
    },
    "/ISAPI/Thermal/channels/<ID>/fireDetection/advanceParam": {
        "PUT": "Change the fine settings of the fire detection."
    },
    "/ISAPI/Thermal/channels/<ID>/shipsDetection": {
        "DELETE": "Remove all of the scenes of the ship detection.",
        "PUT": "Change all of the scenes of the ship detection at once.",
    },
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>": {"DELETE": "Remove a scene of the ship detection."},
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/captureRatio": {
        "PUT": "Change the zoom the ship detection takes its pictures at."
    },
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/dredgerDetection/regions": {
        "PUT": "Change all of the dredger rules of a scene at once."
    },
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/dredgerDetection/regions/<ID>": {
        "PUT": "Change a dredger rule of a scene."
    },
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/goto": {"PUT": "Show a scene of the ship detection."},
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/resetCount": {
        "PUT": "Reset the ships counted in a scene."
    },
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/shipFlowDetection/regions": {
        "PUT": "Change all of the ship counting rules of a scene at once."
    },
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/shipFlowDetection/regions/<ID>": {
        "PUT": "Change a ship counting rule of a scene."
    },
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/shipsFunctionMode": {
        "PUT": "Change what the ship detection of a scene does."
    },
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/sceneTrace": {
        "PUT": "Rotate through the scenes of the ship detection."
    },
    "/ISAPI/Thermal/channels/<ID>/streamParam": {
        "PUT": "Change whether the thermal stream carries temperatures."
    },
    "/ISAPI/Thermal/channels/<ID>/temperatureCorrect": {"POST": "Calibrate the temperatures."},
    "/ISAPI/Thermal/channels/<ID>/thermalDataConversion": {
        "POST": "Convert raw thermal data to temperatures."
    },
    "/ISAPI/Thermal/channels/<ID>/thermIntell": {"PUT": "Change which thermal function is on."},
    "/ISAPI/Thermal/channels/<ID>/thermometry/<SID>/alarmRules/temperatureIntervalMeasurement": {
        "PUT": "Change how often the temperature alarm of a scene measures."
    },
    "/ISAPI/Thermal/channels/<ID>/thermometry/pixelToPixelParam": {
        "PUT": "Change the measuring of every pixel's temperature."
    },
    "/ISAPI/Thermal/channels/<ID>/thermometry/realTimethermometry/rules": {
        "POST": "Read the temperatures of every rule now."
    },
    "/ISAPI/Thermal/channels/<ID>/thermometry/realTimethermometry/rules/<RuleID>": {
        "POST": "Read the temperature of a rule now."
    },
    "/ISAPI/Traffic/ANPR/alarmHttpPushProtocol": {"PUT": "Change how plates are posted to a server."},
    "/ISAPI/Traffic/channels/<ID>/addrInfo": {"PUT": "Change the address shown over the video."},
    "/ISAPI/Traffic/channels/<ID>/baseParam/<SID>": {
        "PUT": "Change the name of a scene of a traffic camera."
    },
    "/ISAPI/Traffic/channels/<ID>/CurVehicleDetectMode": {"PUT": "Change the mode of the plate recognition."},
    "/ISAPI/Traffic/channels/<ID>/edfForceManualCapSwitch": {
        "PUT": "Change whether evidence is always taken by hand."
    },
    "/ISAPI/Traffic/channels/<ID>/edfManualItsCap": {"PUT": "Change the evidence taken by hand."},
    "/ISAPI/Traffic/channels/<ID>/eventTrigger": {"PUT": "Change what a plate triggers."},
    "/ISAPI/Traffic/channels/<ID>/HVTVehicleDetects/<SID>": {
        "PUT": "Change the mixed traffic detection of a scene."
    },
    "/ISAPI/Traffic/channels/<ID>/licensePlateAuditData": {
        "PUT": "Import the allowed and blocked plates of a camera."
    },
    "/ISAPI/Traffic/channels/<ID>/manualItsCap": {"PUT": "Take a picture of a violation by hand."},
    "/ISAPI/Traffic/channels/<ID>/picParam": {"PUT": "Change how vehicle pictures are taken."},
    "/ISAPI/Traffic/channels/<ID>/picParam/capturePicOverlay/info": {
        "PUT": "Change all of the texts over a vehicle picture at once."
    },
    "/ISAPI/Traffic/channels/<ID>/picParam/capturePicOverlay/info/<ID>": {
        "PUT": "Change a text over a vehicle picture."
    },
    "/ISAPI/Traffic/channels/<ID>/picParam/capturePicOverlays": {
        "PUT": "Change how the texts over a vehicle picture look."
    },
    "/ISAPI/Traffic/channels/<ID>/picParam/mergePicOverlays/info": {
        "PUT": "Change all of the texts over a joined vehicle picture at once."
    },
    "/ISAPI/Traffic/channels/<ID>/picParam/mergePicOverlays/info/<ID>": {
        "PUT": "Change a text over a joined vehicle picture."
    },
    "/ISAPI/Traffic/ContentMgmt/autoUpdateblackList": {
        "PUT": "Change how the blocked plates update themselves."
    },
    "/ISAPI/Traffic/ContentMgmt/ChannelMatch": {"POST": "Add a link between traffic cameras."},
    "/ISAPI/Traffic/ContentMgmt/ChannelMatch/<ID>": {
        "DELETE": "Remove a link between traffic cameras.",
        "PUT": "Change a link between traffic cameras.",
    },
    "/ISAPI/Traffic/ContentMgmt/ChannelMatch/config": {
        "PUT": "Change all of the links between traffic cameras at once."
    },
    "/ISAPI/Traffic/ContentMgmt/dataOperation": {"POST": "Search or remove the vehicles that passed."},
    "/ISAPI/Traffic/ContentMgmt/FaceEvidence/config": {"PUT": "Change the faces kept as traffic evidence."},
    "/ISAPI/Traffic/ContentMgmt/FaceEvidence/FaceChannelMatch": {
        "POST": "Add a link to a camera of drivers' faces."
    },
    "/ISAPI/Traffic/ContentMgmt/FaceEvidence/FaceChannelMatch/<ID>": {
        "DELETE": "Remove a link to a camera of drivers' faces.",
        "PUT": "Change a link to a camera of drivers' faces.",
    },
    "/ISAPI/Traffic/ContentMgmt/FaceEvidence/FaceChannelMatch/config": {
        "PUT": "Change all of the links to the cameras of drivers' faces at once."
    },
    "/ISAPI/Traffic/ContentMgmt/InputProxy/channels": {
        "PUT": "Change all of the traffic cameras of a recorder at once."
    },
    "/ISAPI/Traffic/ContentMgmt/InputProxy/channels/<ID>": {"PUT": "Change a traffic camera of a recorder."},
    "/ISAPI/Traffic/ContentMgmt/InputProxy/channels/<ID>/basic": {
        "PUT": "Change the place a traffic camera watches."
    },
    "/ISAPI/Traffic/ContentMgmt/picModel": {"PUT": "Change the search of vehicles by picture."},
    "/ISAPI/Traffic/ContentMgmt/picRecInfo": {
        "POST": "Search the pictures and video of vehicles that passed."
    },
    "/ISAPI/Traffic/ContentMgmt/RemoteHost/<ID>": {"PUT": "Change a server traffic data is sent to."},
    "/ISAPI/Traffic/ContentMgmt/RemoteHost/Statistics": {"POST": "Read how much traffic data was sent."},
    "/ISAPI/Traffic/ContentMgmt/RemoteHost/UploadCtrl": {"PUT": "Send traffic data again."},
    "/ISAPI/Traffic/ContentMgmt/Section": {
        "POST": "Add a stretch of road where the average speed is measured."
    },
    "/ISAPI/Traffic/ContentMgmt/Section/<ID>": {
        "DELETE": "Remove a stretch of road where the average speed is measured.",
        "PUT": "Change a stretch of road where the average speed is measured.",
    },
    "/ISAPI/Traffic/ContentMgmt/Section/config": {"PUT": "Change how the average speed is measured."},
    "/ISAPI/Traffic/ContentMgmt/SlaveSystem/config/LcdCfg": {
        "PUT": "Change the LCD screen of a traffic terminal."
    },
    "/ISAPI/Traffic/ContentMgmt/SlaveSystem/config/PowerCfg": {
        "PUT": "Change the power supply of a traffic terminal."
    },
    "/ISAPI/Traffic/ContentMgmt/SlaveSystem/searchData/powerData": {
        "POST": "Search the power data of a traffic terminal."
    },
    "/ISAPI/Traffic/ContentMgmt/Statistic/config": {"PUT": "Change how traffic statistics are made."},
    "/ISAPI/Traffic/dockStation/basicInfo": {"PUT": "Change the name and number of a dock station."},
    "/ISAPI/Traffic/dockStation/deviceManagement": {"POST": "Add a body camera of a dock station."},
    "/ISAPI/Traffic/dockStation/deviceManagement/<ID>": {
        "DELETE": "Remove a body camera of a dock station.",
        "PUT": "Change a body camera of a dock station.",
    },
    "/ISAPI/Traffic/dockStation/information": {"PUT": "Change what a dock station is notified of."},
    "/ISAPI/Traffic/dockStation/personManagement": {"POST": "Add a person of a dock station."},
    "/ISAPI/Traffic/dockStation/personManagement/<ID>": {
        "DELETE": "Remove a person of a dock station.",
        "PUT": "Change a person of a dock station.",
    },
    "/ISAPI/Traffic/dockStation/platformConfig/schedule": {
        "PUT": "Change when a dock station uploads its files."
    },
    "/ISAPI/Traffic/dockStation/slot/open": {"PUT": "Open a slot of a dock station."},
    "/ISAPI/Traffic/plateList": {"PUT": "Import the allowed and blocked plates."},
    "/ISAPI/Traffic/signal": {"PUT": "Change the traffic lights."},
    "/ISAPI/Traffic/upgradeByUSB": {"PUT": "Update the firmware from a USB drive."},
}
"""What each write does, by path and method."""

FLAGS: Final[dict[str, tuple[str, ...]]] = {
    "/ISAPI/AccessControl/Attendance/planTemplate/<TemplateNo>": ("isSupportAttendancePlanTemplate",),
    "/ISAPI/AccessControl/Attendance/weekPlan/<PlanNo>": ("isSupportAttendanceWeekPlan",),
    "/ISAPI/AccessControl/CaptureIDInfo": ("isSupportCaptureIDInfo",),
    "/ISAPI/AccessControl/CardVerificationRule": ("isSupportCardVerificationRule",),
    "/ISAPI/AccessControl/ClearAntiSneak": ("isSupportClearAntiSneak", "isSupportClearAntiSneakCfg"),
    "/ISAPI/AccessControl/ClearAntiSneakCfg": ("isSupportClearAntiSneak", "isSupportClearAntiSneakCfg"),
    "/ISAPI/AccessControl/ClearCardRecord": ("isSupportClearCardRecord",),
    "/ISAPI/AccessControl/ClearEventCardLinkageCfg": ("isSupportClearEventCardLinkageCfg",),
    "/ISAPI/AccessControl/ClearGroupCfg": ("isSupportClearGroupCfg",),
    "/ISAPI/AccessControl/ClearPlansCfg": ("isSupportClearPlansCfg",),
    "/ISAPI/AccessControl/ClearSubmarineBack": ("isSupportClearSubmarineBack",),
    "/ISAPI/AccessControl/Configuration/attendanceMode": ("isSupportAttendanceMode",),
    "/ISAPI/AccessControl/Configuration/lockType": ("isSupportLockTypeCfg",),
    "/ISAPI/AccessControl/Configuration/safetyHelmetDetection": ("isSupportSafetyHelmetDetection",),
    "/ISAPI/AccessControl/EventCardLinkageCfg/<ID>": ("isSupportEventCardLinkageCfg",),
    "/ISAPI/AccessControl/EventOptimizationCfg": ("isSupportEventOptimizationCfg",),
    "/ISAPI/AccessControl/FaceCompareCond": ("isSupportFaceCompareCond",),
    "/ISAPI/AccessControl/FaceRecognizeMode": ("isSupportFaceRecognizeMode",),
    "/ISAPI/AccessControl/IDCardInfoEvent": ("isSupportIDCardInfoEvent",),
    "/ISAPI/AccessControl/keyCfg/<ID>/attendance": ("isSupportKeyCfgAttendance",),
    "/ISAPI/AccessControl/LogModeCfg": ("isSupportLogModeCfg",),
    "/ISAPI/AccessControl/M1CardEncryptCfg": ("isSupportM1CardEncryptCfg",),
    "/ISAPI/AccessControl/OSDPModify/<ID>": ("isSupportOSDPModify",),
    "/ISAPI/AccessControl/PhoneDoorRightCfg/<ID>": ("isSupportPhoneDoorRightCfg",),
    "/ISAPI/AccessControl/ReaderAcrossHost": ("isSupportReaderAcrossHost",),
    "/ISAPI/AccessControl/ServerDevice": ("isSupportServerDevice",),
    "/ISAPI/AccessControl/SmsRelativeParam": ("isSupportSmsRelativeParam",),
    "/ISAPI/AccessControl/StartReaderInfo": ("isSupportStartReaderInfo",),
    "/ISAPI/AccessControl/SubmarineBack": ("isSupportSubmarineBack",),
    "/ISAPI/AccessControl/SubmarineBackMode": ("isSupportSubmarineBackMode",),
    "/ISAPI/AccessControl/UserInfoDetail/Delete": ("isSupportUserInfoDetailDelete",),
    "/ISAPI/AccessControl/Verification/ttsText": ("isSupportTTSText",),
    "/ISAPI/AccessControl/WiegandRuleCfg": ("isSupportWiegandRuleCfg",),
    "/ISAPI/ContentMgmt/channels/<ID>/cloudStorage": ("isSupportCloudStorageParameter",),
    "/ISAPI/ContentMgmt/channels/<ID>/cloudStorage/<ID>": ("isSupportCloudStorageParameter",),
    "/ISAPI/ContentMgmt/download/toUSB": ("isSupportDownloadToUSB",),
    "/ISAPI/ContentMgmt/InputProxy/channels/<ID>/video/overlays": ("isSupportVideoOverlays",),
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/<ID>/patrols": ("isSupportPatrols",),
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/<ID>/patrols/<ID>": ("isSupportPatrols",),
    "/ISAPI/ContentMgmt/record/control/remark": ("isSupportRemark",),
    "/ISAPI/ContentMgmt/spare": ("isSupportSpare",),
    "/ISAPI/ContentMgmt/Storage/ExtraInfo": ("isSupportStorageExtraInfo",),
    "/ISAPI/ContentMgmt/Storage/ssd/<ID>/upgrade": ("isSupportSSDUpgrade",),
    "/ISAPI/ContentMgmt/StreamingProxy/channels/<ID>/PictureByUrl": ("isSupportPictureByUrl",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/baseMap": ("isSupportBaseMap",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/baseMap/<ID>": ("isSupportBaseMap",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/decodeDelay": ("isSupportDecodeDelay",),
    "/ISAPI/DisplayDev/VideoWall/baseMap": ("isSupportBaseMap",),
    "/ISAPI/DisplayDev/VideoWall/baseMap/<ID>": ("isSupportBaseMap",),
    "/ISAPI/DisplayDev/VideoWall/baseMap/circle": ("isSupportBaseMapCircle",),
    "/ISAPI/DisplayDev/VideoWall/baseMap/circle/<ID>": ("isSupportBaseMapCircle",),
    "/ISAPI/Event/notification/subscribeEvent/<ID>": ("isSupportSubscribeEvent",),
    "/ISAPI/Event/schedules/faceLib/<ID>/<FDID>": ("isSupportFaceLib",),
    "/ISAPI/Event/triggers/notifications/AudioAlarm/customAudio": ("isSupportCustomAudio",),
    "/ISAPI/Event/triggers/thermalCalibrationFileException": ("isSupportThermalCalibrationFileException",),
    "/ISAPI/Image/Channels/<ID>/icr": ("isSupportIcr",),
    "/ISAPI/Image/Channels/<ID>/multishut": ("isSupportMultishut",),
    "/ISAPI/Image/channels/<ID>/sectionCtrl": ("isSupportSectionCtrl",),
    "/ISAPI/Intelligent/channels/<ID>/faceContrast/faceScore": ("isSupportFaceScore",),
    "/ISAPI/Intelligent/channels/<ID>/intelliTrace": ("isSupportIntelliTrace",),
    "/ISAPI/Intelligent/channels/<ID>/intelliTrace/<SID>": ("isSupportIntelliTrace",),
    "/ISAPI/Intelligent/channels/<ID>/intersectionAnalysis": ("isSupportIntersectionAnalysis",),
    "/ISAPI/Intelligent/channels/<ID>/manualPersonArmingTrack": ("isSupportManualPersonArmingTrack",),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection": ("isSupportMixedTargetDetection",),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/capturePicOverlap": (
        "isSupportCapturePicOverlap",
    ),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/capturePicture": ("isSupportCapturePicture",),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/overlay/OSDReset": ("isSupportOSDReset",),
    "/ISAPI/Intelligent/channels/<ID>/personArmingTrack": ("isSupportPersonArmingTrack",),
    "/ISAPI/Intelligent/channels/<ID>/personArmingTrack/advanceConfiguration": (
        "isSupportAdvanceConfig",
        "isSupportAdvanceConfiguration",
    ),
    "/ISAPI/Intelligent/channels/<ID>/personQueueDetection/rawDataFile": ("isSupportRawDataFile",),
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection": ("isSupportSafetyHelmetDetection",),
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection/advanceConfiguration": (
        "isSupportAdvanceConfig",
        "isSupportAdvanceConfiguration",
    ),
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection/search": (
        "isSupportSafetyHelmetDetectionSearch",
    ),
    "/ISAPI/Intelligent/channels/<ID>/Shield": ("isSupportShield",),
    "/ISAPI/Intelligent/channels/<ID>/Shield/<ID>": ("isSupportShield",),
    "/ISAPI/Intelligent/channels/<ID>/zoomRatio/<SID>/goto": ("isSupportZoomRatioGoto",),
    "/ISAPI/Intelligent/faceContrast/faceScore": ("isSupportFaceScore",),
    "/ISAPI/Intelligent/FDLib": ("isSupportFDLib",),
    "/ISAPI/Intelligent/FDLib/FCSearch/dataPackage": ("isSupportFCSearchDataPackage",),
    "/ISAPI/Intelligent/HBDLib": ("isSupportHBDLib",),
    "/ISAPI/Intelligent/HBDLib/<HBDID>": ("isSupportHBDLib",),
    "/ISAPI/Intelligent/HBDLib/manualModeling/<HBDID>": ("isSupportManualModeling",),
    "/ISAPI/Intelligent/humanRecognition": ("isSupportHumanRecognition",),
    "/ISAPI/Intelligent/safetyHelmetDetection/search": ("isSupportSafetyHelmetDetectionSearch",),
    "/ISAPI/ITC/carFeatureParam": ("isSupportCarFeatureParam",),
    "/ISAPI/ITC/continueCap": ("isSupportContinueCap",),
    "/ISAPI/ITC/Entrance/entranceParam": ("isSupportEntranceCap",),
    "/ISAPI/ITC/Entrance/lampCtrl": ("isSupportLampCtrl",),
    "/ISAPI/ITC/Entrance/WizardDeviceInfo/<ID>": ("isSupportWizardDeviceInfo",),
    "/ISAPI/ITC/Entrance/WizardFirstLogin/<ID>": ("isSupportWizardFirstLogin",),
    "/ISAPI/ITC/EvidenceDictionary": ("isSupportEvidenceDictionary",),
    "/ISAPI/ITC/illegalDictionary": ("isSupportIllegalDictionary",),
    "/ISAPI/ITC/ITCSetUp": ("isSupportITCSetUp",),
    "/ISAPI/ITC/PlateRecognitionParam": ("isSupportPlateRecognitionParam",),
    "/ISAPI/ITC/radarMeasurement": ("isSupportRadarMeasurement",),
    "/ISAPI/ITC/radarSetUp": ("isSupportRadarSetUp",),
    "/ISAPI/ITC/trafficParam": ("isSupportTraffic", "isSupportTrafficParam"),
    "/ISAPI/ITC/TriggerMode/plateRecognition/<ID>": ("isSupportPlateRecognitionParam",),
    "/ISAPI/MasterSlaveTracking/channels/<ID>/slaveCamera/<ID>": ("isSupportSlaveCameraCfg",),
    "/ISAPI/MasterSlaveTracking/channels/<ID>/slaveCamera/<ID>/tracking": ("isSupportSlaveCameraTracking",),
    "/ISAPI/MasterSlaveTracking/channels/<ID>/slaveCamera/<ID>/trackingRatio": (
        "isSupportSlaveCameraTrackingRatio",
        "isSupportTrackingRatioCfg",
    ),
    "/ISAPI/MasterSlaveTracking/linkedTracking": ("isSupportLinkedTracking",),
    "/ISAPI/Parking/channels/<ID>/TMEVoiceConfiguration": ("isSupportTMEVoiceConfiguration",),
    "/ISAPI/Parking/channels/<ID>/voiceBroadcastInfo": ("isSupportVoiceBroadcastInfo",),
    "/ISAPI/Parking/channels/<ID>/VoiceFileList": ("isSupportVoiceFileList",),
    "/ISAPI/PTZCtrl/channels/<ID>/gyroVerify": ("isSupportGyroVerify",),
    "/ISAPI/PTZCtrl/channels/<ID>/lensCorrection": ("isSupportLensCorrection",),
    "/ISAPI/Publish/ProgramMgr/program/<ID>/thumbnail/upload": ("isSupportProgramThumbnailUpload",),
    "/ISAPI/Publish/TerminalMgr/bindIPC/<ID>": ("isSupportBindIPC",),
    "/ISAPI/Publish/TerminalMgr/inputPlanCfg": ("isSupportInputPlan",),
    "/ISAPI/Publish/TerminalMgr/switchPlanCfg": ("isSupportSwitchPlan",),
    "/ISAPI/Publish/TerminalMgr/terminals/batchProgress": ("isSupportBatchProgress",),
    "/ISAPI/Publish/TerminalMgr/terminals/batchUpgradeProgress": ("isSupportBatchUpgradeProgress",),
    "/ISAPI/Publish/TerminalMgr/volumePlanCfg": ("isSupportVolumePlan",),
    "/ISAPI/SDT/HFPD": ("isSupportHFPD",),
    "/ISAPI/SDT/LFPD": ("isSupportLFPD",),
    "/ISAPI/SDT/Management/IntelligentSearch": ("isSupportIntelligentSearch",),
    "/ISAPI/Security/deviceCertificate/certificateRevocation": ("isSupportCertificateRevocation",),
    "/ISAPI/Security/doubleVerification/UsersPermission/<ID>": ("isSupportUsersPermissionConfig",),
    "/ISAPI/Security/email/parameter": ("isSupportEmail",),
    "/ISAPI/Security/RTSPCertificate": ("isSupportRTSPCertificate",),
    "/ISAPI/Security/UserPermission": ("isSupportUserPermissionCfg",),
    "/ISAPI/Security/UserPermission/<ID>": ("isSupportUserPermissionCfg",),
    "/ISAPI/Smart/RadarChannels/<ID>/radarFieldDetection": ("isSupportRadarFieldDetection",),
    "/ISAPI/Smart/RadarChannels/<ID>/radarLineDetection": ("isSupportRadarLineDetection",),
    "/ISAPI/Streaming/channels/<ID>/metadata": ("isSupportMetadata",),
    "/ISAPI/Streaming/channels/<ID>/Metadata/<type>": ("isSupportMetadata",),
    "/ISAPI/Streaming/channels/<ID>/metadata/subscribeType": ("isSupportSubscribeType",),
    "/ISAPI/System/autoSwitch": ("isSupportAutoSwitch",),
    "/ISAPI/System/Bluetooth/ibeaconParam": ("isSupportIbeacon",),
    "/ISAPI/System/Board/<ID>/config": ("isSupportBoard",),
    "/ISAPI/System/Board/config": ("isSupportBoard",),
    "/ISAPI/System/channels/<ID>/vibrationDetection": ("isSupportVibrationDetection",),
    "/ISAPI/System/diagnosedData/parameter": ("isSupportDiagnosedData", "isSupportDiagnosedDataParameter"),
    "/ISAPI/System/discoveryMode": ("isSupportDiscoveryMode",),
    "/ISAPI/System/factoryReset": ("isSupportFactoryReset",),
    "/ISAPI/System/guardAgainstTheft": ("isSupportGuardAgainstTheft",),
    "/ISAPI/System/logServer/test": ("isSupportLogServerTest",),
    "/ISAPI/System/moduleLock/config": ("isSupportModuleLock",),
    "/ISAPI/System/Network/Bond/<ID>": ("isSupportBond",),
    "/ISAPI/System/Network/DDNS": ("isSupportDDNS", "isSupportDdns"),
    "/ISAPI/System/Network/DDNS/<ID>": ("isSupportDDNS", "isSupportDdns"),
    "/ISAPI/System/Network/Ehome": ("isSupportEhome",),
    "/ISAPI/System/Network/EZVIZ": ("isSupportEZVIZ",),
    "/ISAPI/System/Network/EZVIZ/unbind": ("isSupportEZVIZUnbind",),
    "/ISAPI/System/Network/ftp": ("isSupportFTP", "isSupportFtp"),
    "/ISAPI/System/Network/ftp/<ID>": ("isSupportFTP", "isSupportFtp"),
    "/ISAPI/System/Network/interfaces/<ID>/dynamicHostName": ("isSupportDynamicHostName",),
    "/ISAPI/System/Network/interfaces/<ID>/ipAddress": ("isSupportIPAddress",),
    "/ISAPI/System/Network/interfaces/<ID>/wireless": ("isSupportWireless",),
    "/ISAPI/System/Network/interfaces/<ID>/WPS": ("isSupportWPS",),
    "/ISAPI/System/Network/interfaces/<ID>/WPS/devicePinCodeUpdate": ("isSupportDevicePinCodeUpdate",),
    "/ISAPI/System/Network/ipFilter": ("isSupportIPFilter",),
    "/ISAPI/System/Network/MACFilter": ("isSupportMACFilter",),
    "/ISAPI/System/Network/POE": ("isSupportPOEConfiguration",),
    "/ISAPI/System/Network/ssh": ("isSupportSSH",),
    "/ISAPI/System/Network/UPnP": ("isSupportUpnp",),
    "/ISAPI/System/Network/verificationCodeCheck": ("isSupportVerificationCodeCheck",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/messageConfig": ("isSupportMessageConfig",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/trafficMonitor": ("isSupportTrafficMonitor",),
    "/ISAPI/System/onlineUpgrade/ignoreCurrentVersion": ("isSupportIgnoreCurrentVersion",),
    "/ISAPI/System/PictureServer": ("isSupportPictureServer",),
    "/ISAPI/System/shutdown": ("isSupportShutdown",),
    "/ISAPI/System/SSDFileSystem/format": ("isSupportSSDFileSystemFormat",),
    "/ISAPI/System/SSDFileSystem/upgrade": ("isSupportSSDFileSystemUpgrade",),
    "/ISAPI/System/syncSignalOutput/<ID>": ("isSupportSyncSignalOutput",),
    "/ISAPI/System/unitConfig": ("isSupportUnitConfig",),
    "/ISAPI/System/userLock/config": ("isSupportUserLock",),
    "/ISAPI/System/Video/inputs/channels/<ID>/counting/posInfoOverlay": ("isSupportPosInfoOverlay",),
    "/ISAPI/System/Video/inputs/channels/<ID>/picInfoOverlap": ("isSupportPicInfoOverlap",),
    "/ISAPI/System/Video/inputs/channels/counting/collection": ("isSupportCountingCollection",),
    "/ISAPI/System/Video/inputs/channels/heatMap/collection": ("isSupportHeatmapCollection",),
    "/ISAPI/System/Video/outputs/PreviewSwitch": ("isSupportPreviewSwitch",),
    "/ISAPI/Thermal/channels/<ID>/fireDetection/advanceParam": (
        "isSupportAdvanceConfig",
        "isSupportAdvanceConfiguration",
    ),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection": ("isSupportShipsDetection",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>": ("isSupportShipsDetection",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/captureRatio": ("isSupportCaptureRatio",),
    "/ISAPI/Thermal/channels/<ID>/thermometry/<SID>/alarmRules/temperatureIntervalMeasurement": (
        "isSupportTemperatureIntervalMeasurement",
    ),
    "/ISAPI/Traffic/channels/<ID>/addrInfo": ("isSupportAddrInfo",),
    "/ISAPI/Traffic/channels/<ID>/picParam/capturePicOverlays": ("isSupportCapturePicOverlays",),
    "/ISAPI/Traffic/plateList": ("isSupportPlateList",),
    "/ISAPI/Traffic/upgradeByUSB": ("isSupportUpgradeByUSB",),
}
"""The capability flags that announce a path, for those known."""

RISKY: Final[frozenset[str]] = frozenset(
    {
        "/ISAPI/AccessControl/CardOperations/encryption",
        "/ISAPI/AccessControl/ClearGroupCfg",
        "/ISAPI/AccessControl/ClearPictureCfg",
        "/ISAPI/AccessControl/ClearPlansCfg",
        "/ISAPI/AccessControl/Configuration/lockType",
        "/ISAPI/AccessControl/OfflineCapture/DataCollections",
        "/ISAPI/AccessControl/UserInfoDetail/Delete",
        "/ISAPI/ContentMgmt/InputProxy/channels/activate",
        "/ISAPI/ContentMgmt/record/control/cleanUp",
        "/ISAPI/ContentMgmt/Storage/dataReconstruction",
        "/ISAPI/ContentMgmt/Storage/hdd/<ID>",
        "/ISAPI/ContentMgmt/Storage/hdd/<ID>/encryptFormat",
        "/ISAPI/ContentMgmt/Storage/hdd/<ID>/encryptVerfy",
        "/ISAPI/ContentMgmt/Storage/hdd/<ID>/format",
        "/ISAPI/ContentMgmt/storage/hdd/clearingSpace",
        "/ISAPI/ContentMgmt/Storage/hdd/format",
        "/ISAPI/ContentMgmt/Storage/hdd/specifyHddFormat",
        "/ISAPI/ContentMgmt/Storage/ssd/<ID>/upgrade",
        "/ISAPI/Intelligent/FDLib",
        "/ISAPI/Intelligent/HBDLib",
        "/ISAPI/Publish/TerminalMgr/terminals/<ID>/upgrade",
        "/ISAPI/Publish/TerminalMgr/terminals/adbDebug/<ID>",
        "/ISAPI/Publish/TerminalMgr/terminals/adbDebug/batch",
        "/ISAPI/Publish/TerminalMgr/terminals/batchUpgradeProgress",
        "/ISAPI/Publish/TerminalMgr/terminals/upgrade",
        "/ISAPI/Security/adminAccesses",
        "/ISAPI/Security/adminAccesses/<ID>",
        "/ISAPI/Security/advanced",
        "/ISAPI/Security/certificate/select/<functinName>",
        "/ISAPI/Security/challenge",
        "/ISAPI/Security/CommuMode",
        "/ISAPI/Security/deviceCertificate",
        "/ISAPI/Security/deviceCertificate/certificateRevocation",
        "/ISAPI/Security/deviceCertificate/certificates/<ID>",
        "/ISAPI/Security/deviceCertificate/certificates/<ID>/recreate",
        "/ISAPI/Security/deviceCertificate/certificates/recreate",
        "/ISAPI/Security/email/parameter",
        "/ISAPI/Security/emailCertification",
        "/ISAPI/Security/illegalLoginLock",
        "/ISAPI/Security/questionConfiguration",
        "/ISAPI/Security/RTSPCertificate",
        "/ISAPI/Security/serverCertificate/certificate",
        "/ISAPI/Security/serverCertificate/certificates/<customID>",
        "/ISAPI/Security/serverCertificate/certSignReq",
        "/ISAPI/Security/serverCertificate/selfSignCert",
        "/ISAPI/Security/UserPermission",
        "/ISAPI/Security/UserPermission/<ID>",
        "/ISAPI/Security/UserPermission/<ID>/localPermission",
        "/ISAPI/Security/UserPermission/<ID>/remotePermission",
        "/ISAPI/Security/UserPermission/anonymouslogin",
        "/ISAPI/Security/users",
        "/ISAPI/Security/users/<ID>",
        "/ISAPI/Security/users/search",
        "/ISAPI/Security/webCertificate",
        "/ISAPI/Streaming/channels",
        "/ISAPI/Streaming/encryption",
        "/ISAPI/Streaming/encryption/secretKey",
        "/ISAPI/System/activate",
        "/ISAPI/System/factoryReset",
        "/ISAPI/System/fileExport",
        "/ISAPI/System/keypadLock/config",
        "/ISAPI/System/Network/Bond/<ID>",
        "/ISAPI/System/Network/EZVIZ/secretKey",
        "/ISAPI/System/Network/EZVIZ/unbind",
        "/ISAPI/System/Network/interfaces/<ID>/discovery",
        "/ISAPI/System/Network/interfaces/<ID>/dynamicHostName",
        "/ISAPI/System/Network/interfaces/<ID>/ieee802.1x",
        "/ISAPI/System/Network/interfaces/<ID>/ipAddress",
        "/ISAPI/System/Network/interfaces/<ID>/link",
        "/ISAPI/System/Network/interfaces/<ID>/NetworkMode",
        "/ISAPI/System/Network/interfaces/<ID>/wireless",
        "/ISAPI/System/Network/interfaces/<ID>/wirelessServer",
        "/ISAPI/System/Network/interfaces/<ID>/wirelessServerStatus",
        "/ISAPI/System/Network/interfaces/<ID>/wirelessStatus",
        "/ISAPI/System/Network/interfaces/<ID>/WPS",
        "/ISAPI/System/Network/interfaces/<ID>/WPS/AutoConnect",
        "/ISAPI/System/Network/interfaces/<ID>/WPS/devicePinCodeUpdate",
        "/ISAPI/System/Network/ipFilter",
        "/ISAPI/System/Network/MACFilter",
        "/ISAPI/System/Network/POE",
        "/ISAPI/System/Network/ssh",
        "/ISAPI/System/Network/StaticRoute",
        "/ISAPI/System/Network/telnetd",
        "/ISAPI/System/onlineUpgrade/deviceParameter",
        "/ISAPI/System/onlineUpgrade/downloadPackage",
        "/ISAPI/System/onlineUpgrade/downloadPackage/pause",
        "/ISAPI/System/onlineUpgrade/downloadPackage/resume",
        "/ISAPI/System/onlineUpgrade/ignoreCurrentVersion",
        "/ISAPI/System/onlineUpgrade/upgradeWithoutDownload",
        "/ISAPI/System/Serial/ports/command",
        "/ISAPI/System/shutdown",
        "/ISAPI/System/SSDFileSystem/format",
        "/ISAPI/System/SSDFileSystem/upgrade",
        "/ISAPI/System/userLock/config",
        "/ISAPI/System/userLock/unlockUser",
        "/ISAPI/Traffic/upgradeByUSB",
    }
)
"""The paths that can lose the device, its data or the access to it."""

PRODUCT_LINES: Final[dict[str, tuple[str, ...]]] = {
    "/ISAPI/AccessControl/AcsEvent/StorageCfg": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/Attendance/planTemplate/<TemplateNo>": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/Attendance/weekPlan/<PlanNo>": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CaptureIDInfo": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardInfo/Modify": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardInfo/SetUp": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/cardParam": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/clearData": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/controlBlock": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/customData": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/customData/searchTask": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/dataBlock/<address>": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/dataBlock/control": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/dataTrans": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/encryption": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/localIssueCfg": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/localIssueRequest": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/protocol": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/sectionEncryption": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardOperations/verification": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/CardVerificationRule": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/ClearAntiSneak": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/ClearAntiSneakCfg": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/ClearCardRecord": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/ClearEventCardLinkageCfg": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/ClearGroupCfg": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/ClearPictureCfg": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/ClearPlansCfg": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/ClearSubmarineBack": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/Configuration/attendanceMode": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/Configuration/IRCfg": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/Configuration/lockType": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/Configuration/safetyHelmetDetection": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/EventCardLinkageCfg/<ID>": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/EventOptimizationCfg": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/FaceCompareCond": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/FaceRecognizeMode": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/FingerPrintModify": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/FingerPrintUploadAll": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/IDCardInfoEvent": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/keyCfg/<ID>/attendance": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/LogModeCfg": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/M1CardEncryptCfg": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/OfflineCapture/DataCollections": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/OfflineCapture/DataCollections/<captureNo>": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/OfflineCapture/DataCollections/downloadTask": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/OfflineCapture/DataCollections/searchTask": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/OfflineCapture/dataOutput": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/OfflineCapture/InfoFileTemplateDownload": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/OfflineCapture/ruleInfo": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/OSDPModify/<ID>": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/personInfoExtendName": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/PhoneDoorRightCfg/<ID>": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/ReaderAcrossHost": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/remoteControlPWCfg/door/<ID>": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/remoteControlPWCheck/door/<ID>": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/ServerDevice": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/SmsRelativeParam": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/StartReaderInfo": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/SubmarineBack": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/SubmarineBackHostInfo/ConfigureNo/<ID>": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/SubmarineBackMode": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/SubmarineBackReader/ConfigureNo/<ID>": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/userData": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/UserInfo/Modify": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/UserInfo/Record": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/UserInfoDetail/Delete": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/Verification/ttsText": ("Person-Based Access Control",),
    "/ISAPI/AccessControl/WiegandRuleCfg": ("Person-Based Access Control",),
    "/ISAPI/ContentMgmt/channels/<ID>/cloudStorage": ("Traffic",),
    "/ISAPI/ContentMgmt/channels/<ID>/cloudStorage/<ID>": ("Traffic",),
    "/ISAPI/ContentMgmt/channels/<ID>/cloudStorage/test": ("Traffic",),
    "/ISAPI/ContentMgmt/download/toUSB": ("General",),
    "/ISAPI/ContentMgmt/fileUpload": ("Traffic",),
    "/ISAPI/ContentMgmt/FlashStorage/remove/channels/<ID>": ("Intelligent Analysis", "People Counting"),
    "/ISAPI/ContentMgmt/InputProxy/channels": ("General",),
    "/ISAPI/ContentMgmt/InputProxy/channels/<ID>": ("General",),
    "/ISAPI/ContentMgmt/InputProxy/channels/<ID>/chanCtrl": ("General",),
    "/ISAPI/ContentMgmt/InputProxy/channels/<ID>/deviceInfo": ("General",),
    "/ISAPI/ContentMgmt/InputProxy/channels/<ID>/portMapParam": ("General",),
    "/ISAPI/ContentMgmt/InputProxy/channels/<ID>/video/overlays": ("General",),
    "/ISAPI/ContentMgmt/InputProxy/channels/activate": ("General",),
    "/ISAPI/ContentMgmt/InputProxy/deviceInfo": ("General",),
    "/ISAPI/ContentMgmt/InputProxy/sourceCapability": ("General",),
    "/ISAPI/ContentMgmt/IOProxy/inputs": ("General",),
    "/ISAPI/ContentMgmt/IOProxy/inputs/<ID>": ("General",),
    "/ISAPI/ContentMgmt/IOProxy/outputs": ("General",),
    "/ISAPI/ContentMgmt/IOProxy/outputs/<ID>": ("General",),
    "/ISAPI/ContentMgmt/logConfig": ("General",),
    "/ISAPI/ContentMgmt/logSearch/dataPackage": ("General",),
    "/ISAPI/ContentMgmt/police": ("Traffic",),
    "/ISAPI/ContentMgmt/police/<policeID>": ("Traffic",),
    "/ISAPI/ContentMgmt/policeUpload": ("Traffic",),
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels": ("General",),
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/<ID>": ("General",),
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/<ID>/patrols": ("General",),
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/<ID>/patrols/<ID>": ("General",),
    "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/<ID>/presets": ("General",),
    "/ISAPI/ContentMgmt/record/control/centralStorageBackup": ("Traffic",),
    "/ISAPI/ContentMgmt/record/control/cleanUp": ("General",),
    "/ISAPI/ContentMgmt/record/control/manualRefresh/channels/<ID>": ("General",),
    "/ISAPI/ContentMgmt/record/control/remark": ("General",),
    "/ISAPI/ContentMgmt/record/storageMounts": ("General",),
    "/ISAPI/ContentMgmt/record/tracks": ("General",),
    "/ISAPI/ContentMgmt/record/tracks/<ID>": ("General",),
    "/ISAPI/ContentMgmt/spare": ("General",),
    "/ISAPI/ContentMgmt/spare/backup": ("General",),
    "/ISAPI/ContentMgmt/spare/backup/<ID>": ("General",),
    "/ISAPI/ContentMgmt/spare/master": ("General",),
    "/ISAPI/ContentMgmt/spare/master/<ID>": ("General",),
    "/ISAPI/ContentMgmt/storage": ("General",),
    "/ISAPI/ContentMgmt/Storage/dataReconstruction": ("General",),
    "/ISAPI/ContentMgmt/Storage/ExtraInfo": ("General",),
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>": ("General",),
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/BadSectorsTest/pause": ("General",),
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/BadSectorsTest/resume": ("General",),
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/BadSectorsTest/start": ("General",),
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/BadSectorsTest/stop": ("General",),
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/encryptFormat": ("General",),
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/encryptVerfy": ("General",),
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/format": ("General",),
    "/ISAPI/ContentMgmt/Storage/hdd/<ID>/logProTest": ("General",),
    "/ISAPI/ContentMgmt/storage/hdd/clearingSpace": ("General",),
    "/ISAPI/ContentMgmt/Storage/hdd/format": ("General",),
    "/ISAPI/ContentMgmt/Storage/hdd/specifyHddFormat": ("General",),
    "/ISAPI/ContentMgmt/Storage/quota/<ID>": ("General",),
    "/ISAPI/ContentMgmt/Storage/ssd/<ID>/upgrade": ("General",),
    "/ISAPI/ContentMgmt/StreamingProxy/channels/<ID>/PictureByUrl": ("General",),
    "/ISAPI/DisplayDev/Audio/outputs/channels": ("Display and Control",),
    "/ISAPI/DisplayDev/Audio/outputs/channels/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/Auxiliary/ScreenServer/<ID>/loginCfg": ("Display and Control",),
    "/ISAPI/DisplayDev/Auxiliary/ScreenServer/loginCfg": ("Display and Control",),
    "/ISAPI/DisplayDev/Auxiliary/WallMCU/<ID>/wallConference/<ID>/cycle": ("Display and Control",),
    "/ISAPI/DisplayDev/ScreenCtrl/closeAll": ("Display and Control",),
    "/ISAPI/DisplayDev/ScreenCtrl/openAll": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/inputs/channels": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>/color": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>/cutOff": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>/resolution": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>/text": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/inputs/channels/<ID>/text/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/inputs/channels/resolution": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/inputs/channels/resolution/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/outputs/channels": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/outputs/channels/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/outputs/channels/<ID>/color": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/outputs/identify": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/streaming/channels": ("Display and Control",),
    "/ISAPI/DisplayDev/Video/streaming/channels/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/baseMap": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/baseMap/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/outputs": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/outputs/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/outputs/reset": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/plan": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/plan/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/plan/isRunning": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/scene": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/scene/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/scene/<ID>/activate": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/scene/<ID>/sceneData": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/virtualLED": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/bottom": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/cycle": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/cycle/wallConference": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/decodeDelay": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/osd": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/param": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/playback": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/start": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/stop": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/sub/<ID>/vcaDec": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/<ID>/windows/<ID>/top": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/baseMap": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/baseMap/<ID>": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/baseMap/<ID>/data": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/baseMap/circle": ("Display and Control",),
    "/ISAPI/DisplayDev/VideoWall/baseMap/circle/<ID>": ("Display and Control",),
    "/ISAPI/Event/notification/httpHosts": (
        "ANPR",
        "Facial",
        "General",
        "Heat Map Application",
        "Intelligent Analysis",
        "People Counting",
        "Person-Based Access Control",
        "Queue Management",
        "Thermal",
        "Traffic",
    ),
    "/ISAPI/Event/notification/httpHosts/<ID>": (
        "ANPR",
        "Facial",
        "General",
        "Heat Map Application",
        "Intelligent Analysis",
        "People Counting",
        "Person-Based Access Control",
        "Queue Management",
        "Thermal",
        "Traffic",
    ),
    "/ISAPI/Event/notification/httpHosts/<ID>/test": (
        "ANPR",
        "Facial",
        "General",
        "Heat Map Application",
        "Intelligent Analysis",
        "People Counting",
        "Person-Based Access Control",
        "Queue Management",
        "Thermal",
        "Traffic",
    ),
    "/ISAPI/Event/notification/subscribeEvent/<ID>": ("Facial", "General", "Intelligent Analysis", "Thermal"),
    "/ISAPI/Event/notification/unSubscribeEvent": ("Facial", "General", "Intelligent Analysis", "Thermal"),
    "/ISAPI/Event/schedules/dredgerDetection/<ID>/scene/<SID>": ("Thermal",),
    "/ISAPI/Event/schedules/faceLib/<ID>/<FDID>": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Event/schedules/shipsFlowDetection/<ID>/scene/<SID>": ("Thermal",),
    "/ISAPI/Event/triggers/<ID>": (
        "ANPR",
        "Facial",
        "General",
        "Heat Map Application",
        "Intelligent Analysis",
        "People Counting",
        "Queue Management",
        "Thermal",
        "Traffic",
    ),
    "/ISAPI/Event/triggers/<ID>/<FDID>": ("Facial", "General", "Intelligent Analysis"),
    "/ISAPI/Event/triggers/<ID>/notifications": ("Facial", "General", "Intelligent Analysis"),
    "/ISAPI/Event/triggers/dredgerDetection/<ID>/scene/<SID>": ("Thermal",),
    "/ISAPI/Event/triggers/notifications/AudioAlarm/customAudio": ("General",),
    "/ISAPI/Event/triggers/notifications/AudioAlarm/customAudioInfo": ("General",),
    "/ISAPI/Event/triggers/notifications/whiteLightAlarm": ("Facial", "General", "Intelligent Analysis"),
    "/ISAPI/Event/triggers/shipsFlowDetection/<ID>/scene/<SID>": ("Thermal",),
    "/ISAPI/Event/triggers/thermalCalibrationFileException": (
        "ANPR",
        "Facial",
        "General",
        "Heat Map Application",
        "Intelligent Analysis",
        "People Counting",
        "Queue Management",
        "Thermal",
        "Traffic",
    ),
    "/ISAPI/Image/channels/<ID>/capture": ("General", "Traffic"),
    "/ISAPI/Image/channels/<ID>/capture/color": ("Traffic",),
    "/ISAPI/Image/channels/<ID>/capture/gain": ("Traffic",),
    "/ISAPI/Image/channels/<ID>/capture/LPDE": ("Traffic",),
    "/ISAPI/Image/channels/<ID>/capture/noiseReduce2D": ("Traffic",),
    "/ISAPI/Image/channels/<ID>/capture/plateContrast": ("Traffic",),
    "/ISAPI/Image/channels/<ID>/capture/plateSaturation": ("Traffic",),
    "/ISAPI/Image/channels/<ID>/capture/shadowHighlight": ("Traffic",),
    "/ISAPI/Image/channels/<ID>/capture/shutter": ("Traffic",),
    "/ISAPI/Image/channels/<ID>/dayNightGata": ("General", "Traffic"),
    "/ISAPI/Image/channels/<ID>/DPC/correction": ("Thermal",),
    "/ISAPI/Image/Channels/<ID>/icr": ("General", "Traffic"),
    "/ISAPI/Image/Channels/<ID>/multishut": ("General", "Traffic"),
    "/ISAPI/Image/Channels/<ID>/record": ("General", "Traffic"),
    "/ISAPI/Image/Channels/<ID>/record/color": ("Traffic",),
    "/ISAPI/Image/Channels/<ID>/record/gain": ("Traffic",),
    "/ISAPI/Image/Channels/<ID>/record/noiseReduce2D": ("Traffic",),
    "/ISAPI/Image/Channels/<ID>/record/noiseReduceExt": ("Traffic",),
    "/ISAPI/Image/Channels/<ID>/record/shutter": ("Traffic",),
    "/ISAPI/Image/channels/<ID>/reset": ("General",),
    "/ISAPI/Image/channels/<ID>/restore": ("General",),
    "/ISAPI/Image/channels/<ID>/sectionCtrl": ("General", "Traffic"),
    "/ISAPI/Image/channels/<ID>/targetEnhancement": ("General",),
    "/ISAPI/Intelligent/analysisEngines": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/analysisEngines/<ID>": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/analysisEngines/<ID>/schedule": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/AlgParam": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/channels/<ID>/behaviorRule/<SID>": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/behaviorRule/<SID>/notifications": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/behaviorRule/<SID>/rule/<ID>": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/behaviorRule/<SID>/schedules": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/faceContrast/faceScore": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/channels/<ID>/faceRule/multiScene/<SID>": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/intelliResource": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/channels/<ID>/intelliTrace": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/intelliTrace/<SID>": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/intersectionAnalysis": ("Heat Map Application", "Intelligent Analysis"),
    "/ISAPI/Intelligent/channels/<ID>/intersectionAnalysis/search": (
        "Heat Map Application",
        "Intelligent Analysis",
    ),
    "/ISAPI/Intelligent/channels/<ID>/manualPersonArmingTrack": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/algParam": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/capturePicOverlap": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/capturePicture": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/multiScene": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/multiScene/<SID>": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/overlay": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/mixedTargetDetection/overlay/OSDReset": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/personArmingTrack": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/personArmingTrack/advanceConfiguration": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/personQueueDetection/algParam": (
        "Intelligent Analysis",
        "Queue Management",
    ),
    "/ISAPI/Intelligent/channels/<ID>/personQueueDetection/queueCountingFile": (
        "Intelligent Analysis",
        "Queue Management",
    ),
    "/ISAPI/Intelligent/channels/<ID>/personQueueDetection/queueTimeFile": (
        "Intelligent Analysis",
        "Queue Management",
    ),
    "/ISAPI/Intelligent/channels/<ID>/personQueueDetection/rawDataFile": (
        "Intelligent Analysis",
        "Queue Management",
    ),
    "/ISAPI/Intelligent/channels/<ID>/restoreAlgParam": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection/advanceConfiguration": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection/regions": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection/regions/<ID>": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/safetyHelmetDetection/search": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/Shield": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/channels/<ID>/Shield/<ID>": ("Intelligent Analysis", "People Counting"),
    "/ISAPI/Intelligent/channels/<ID>/zoomRatio/<SID>/goto": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/faceContrast/faceScore": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/faceTemperature/dataStatistics": ("Thermal",),
    "/ISAPI/Intelligent/FDLib": ("Facial", "Intelligent Analysis", "Person-Based Access Control"),
    "/ISAPI/Intelligent/FDLib/<FDID>/data": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/FDLib/<FDID>/importFrom/FDLibSource": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/FDLib/<FDID>/picture/<PID>/imageData": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/FDLib/<FDID>/picture/<PID>/occurrenceData": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/FDLib/<FDID>/picture/<PID>/occurrenceData/<ID>": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/FDLib/asyncImportDatas": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/FDLib/FCSearch/dataPackage": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/FDLib/manualModelingRangeTask": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/FDLib/modelingStatus": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/FDLib/modelingStatusRang": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Intelligent/HBDLib": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/HBDLib/<HBDID>": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/HBDLib/<HBDID>/HBP/<HBPID>": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/HBDLib/extend": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/HBDLib/HBDSearch": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/HBDLib/HBP/delete": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/HBDLib/HBPUploadData": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/HBDLib/manualModeling/<HBDID>": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/HBDLib/manualModelingRangeTask": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/HBDLib/modelingStatus": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/humanModel": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/humanRecognition": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/humanRecognition/Search/channels": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/humanRecognition/Search/channels/<ID>": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/humanRecognition/searchByPic": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/humanRecognition/searchByPic/result": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/humanRecognition/searchByPic/sync": ("Intelligent Analysis",),
    "/ISAPI/Intelligent/safetyHelmetDetection/search": ("Intelligent Analysis",),
    "/ISAPI/ITC/carFeatureParam": ("Traffic",),
    "/ISAPI/ITC/continueCap": ("Traffic",),
    "/ISAPI/ITC/Entrance/entranceParam": ("Traffic",),
    "/ISAPI/ITC/Entrance/lampCtrl": ("Traffic",),
    "/ISAPI/ITC/Entrance/VCL": ("Traffic",),
    "/ISAPI/ITC/Entrance/VCL/config": ("Traffic",),
    "/ISAPI/ITC/Entrance/WizardDeviceInfo/<ID>": ("Traffic",),
    "/ISAPI/ITC/Entrance/WizardFirstLogin/<ID>": ("Traffic",),
    "/ISAPI/ITC/EvidenceDictionary": ("Traffic",),
    "/ISAPI/ITC/illegalDictionary": ("Traffic",),
    "/ISAPI/ITC/illegalDictionary/reset": ("Traffic",),
    "/ISAPI/ITC/ITCSetUp": ("Traffic",),
    "/ISAPI/ITC/PlateRecognitionParam": ("ANPR", "Traffic"),
    "/ISAPI/ITC/radarMeasurement": ("Traffic",),
    "/ISAPI/ITC/radarSetUp": ("Traffic",),
    "/ISAPI/ITC/Snapshot/channels/<ID>/capResInfo": ("Traffic",),
    "/ISAPI/ITC/trafficParam": ("Traffic",),
    "/ISAPI/ITC/TriggerMode/plateRecognition/<ID>": ("Traffic",),
    "/ISAPI/ITC/TriggerMode/postHVT": ("Traffic",),
    "/ISAPI/ITC/TriggerMode/postPRS": ("Traffic",),
    "/ISAPI/ITC/TriggerMode/postRadar/param": ("Traffic",),
    "/ISAPI/ITC/TriggerMode/postRadar/speed": ("Traffic",),
    "/ISAPI/ITC/TriggerMode/postSideRadarSpeed": ("Traffic",),
    "/ISAPI/ITC/TriggerMode/postSingleIO": ("Traffic",),
    "/ISAPI/ITC/TriggerMode/videoEpolice": ("Traffic",),
    "/ISAPI/ITC/TriggerMode/videoMonitor": ("Traffic",),
    "/ISAPI/ITC/uploadPic": ("Traffic",),
    "/ISAPI/ITC/videoMark": ("Traffic",),
    "/ISAPI/MasterSlaveTracking/channels/<ID>/slaveCamera/<ID>": ("General",),
    "/ISAPI/MasterSlaveTracking/channels/<ID>/slaveCamera/<ID>/tracking": ("General",),
    "/ISAPI/MasterSlaveTracking/channels/<ID>/slaveCamera/<ID>/trackingRatio": ("General",),
    "/ISAPI/MasterSlaveTracking/linkedTracking": ("General",),
    "/ISAPI/Parking/channels/<ID>/LEDConfigurations": ("Traffic",),
    "/ISAPI/Parking/channels/<ID>/TMEVoiceConfiguration": ("Traffic",),
    "/ISAPI/Parking/channels/<ID>/voiceBroadcastInfo": ("Traffic",),
    "/ISAPI/Parking/channels/<ID>/VoiceFileList": ("Traffic",),
    "/ISAPI/PTZCtrl/channels/<ID>": ("General",),
    "/ISAPI/PTZCtrl/channels/<ID>/gyroVerify": ("General",),
    "/ISAPI/PTZCtrl/channels/<ID>/lensCorrection": ("General",),
    "/ISAPI/PTZCtrl/channels/<ID>/maxelevation": ("General",),
    "/ISAPI/PTZCtrl/channels/<ID>/presets": ("General", "Thermal"),
    "/ISAPI/PTZCtrl/channels/<ID>/PTZOSDDisplay": ("General",),
    "/ISAPI/PTZCtrl/channels/<ID>/save": ("General",),
    "/ISAPI/PTZCtrl/channels/<ID>/saveptzpoweroff": ("General",),
    "/ISAPI/PTZCtrl/channels/<ID>/zoomFocus": ("General",),
    "/ISAPI/Publish/MaterialMgr/material/<ID>": ("Information Release",),
    "/ISAPI/Publish/MaterialMgr/material/<ID>/upload": ("Information Release",),
    "/ISAPI/Publish/MaterialMgr/material/<ID>/uploadCancel": ("Information Release",),
    "/ISAPI/Publish/MaterialMgr/materialMoreSearch": ("Information Release",),
    "/ISAPI/Publish/orgMgr/organization/<ID>": ("Information Release",),
    "/ISAPI/Publish/orgMgr/organization/delBatch": ("Information Release",),
    "/ISAPI/Publish/ProgramMgr/program": ("Information Release",),
    "/ISAPI/Publish/ProgramMgr/program/<ID>": ("Information Release",),
    "/ISAPI/Publish/ProgramMgr/program/<ID>/page": ("Information Release",),
    "/ISAPI/Publish/ProgramMgr/program/<ID>/page/<ID>": ("Information Release",),
    "/ISAPI/Publish/ProgramMgr/program/<ID>/thumbnail/upload": ("Information Release",),
    "/ISAPI/Publish/ProgramMgr/programBatchInfo": ("Information Release",),
    "/ISAPI/Publish/ProgramMgr/programMoreSearch": ("Information Release",),
    "/ISAPI/Publish/ScheduleMgr/playSchedule": ("Information Release",),
    "/ISAPI/Publish/ScheduleMgr/playSchedule/<ID>": ("Information Release",),
    "/ISAPI/Publish/ScheduleMgr/playSchedule/batchDelete": ("Information Release",),
    "/ISAPI/Publish/ScheduleMgr/playSchedule/status": ("Information Release",),
    "/ISAPI/Publish/ScheduleMgr/playScheduleBatchInfo": ("Information Release",),
    "/ISAPI/Publish/ScheduleMgr/release": ("Information Release",),
    "/ISAPI/Publish/ScheduleMgr/release/cancel": ("Information Release",),
    "/ISAPI/Publish/ScheduleMgr/schedulePlan/<ID>/search": ("Information Release",),
    "/ISAPI/Publish/ScheduleMgr/schedulePlanSearch": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/bindIPC/<ID>": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/inputPlanCfg": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/ntpServers": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/playInfo/Del": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/publishServerAddr": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/switchPlanCfg": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals/<ID>": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals/<ID>/upgrade": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals/adbDebug/<ID>": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals/adbDebug/batch": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals/batchconfig": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals/batchProgress": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals/batchUpgradeProgress": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals/config/<ID>": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals/discovery": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals/resolution": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminals/upgrade": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminalsBatchInfo": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/terminalSearch": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/timeZone": ("Information Release",),
    "/ISAPI/Publish/TerminalMgr/volumePlanCfg": ("Information Release",),
    "/ISAPI/SDT/Face/captureSearch": ("Intelligent Analysis",),
    "/ISAPI/SDT/Face/pictureAnalysis": ("Intelligent Analysis",),
    "/ISAPI/SDT/Face/searchByPic": ("Intelligent Analysis",),
    "/ISAPI/SDT/Face/searchByPic/result": ("Intelligent Analysis",),
    "/ISAPI/SDT/HFPD": ("Facial", "Intelligent Analysis"),
    "/ISAPI/SDT/HFPD/search/dataPackage": ("Facial", "Intelligent Analysis"),
    "/ISAPI/SDT/HFPD/searchTask/eventRecordData": ("Facial", "Intelligent Analysis"),
    "/ISAPI/SDT/HFPD/searchTask/result": ("Facial", "Intelligent Analysis"),
    "/ISAPI/SDT/LFPD": ("Facial", "Intelligent Analysis"),
    "/ISAPI/SDT/LFPD/search/dataPackage": ("Facial", "Intelligent Analysis"),
    "/ISAPI/SDT/LFPD/searchTask/eventRecordData": ("Facial", "Intelligent Analysis"),
    "/ISAPI/SDT/LFPD/searchTask/result": ("Facial", "Intelligent Analysis"),
    "/ISAPI/SDT/LFPD/searchTask/result/recordData": ("Facial", "Intelligent Analysis"),
    "/ISAPI/SDT/Management/analysisResult/search": ("Intelligent Analysis",),
    "/ISAPI/SDT/Management/IntelligentSearch": ("Facial", "General", "Intelligent Analysis"),
    "/ISAPI/SDT/Management/IntelligentSearch/export": ("Facial", "Intelligent Analysis"),
    "/ISAPI/SDT/Management/IntelligentSearch/export/stop": ("Facial", "Intelligent Analysis"),
    "/ISAPI/SDT/Management/Task/<taskID>": ("Facial", "Intelligent Analysis"),
    "/ISAPI/Security/adminAccesses": ("General",),
    "/ISAPI/Security/adminAccesses/<ID>": ("General",),
    "/ISAPI/Security/advanced": ("General",),
    "/ISAPI/Security/certificate/select/<functinName>": ("General",),
    "/ISAPI/Security/challenge": ("General",),
    "/ISAPI/Security/CommuMode": ("General",),
    "/ISAPI/Security/deviceCertificate": ("General",),
    "/ISAPI/Security/deviceCertificate/certificateRevocation": ("General",),
    "/ISAPI/Security/deviceCertificate/certificates/<ID>": ("General",),
    "/ISAPI/Security/deviceCertificate/certificates/<ID>/recreate": ("General",),
    "/ISAPI/Security/deviceCertificate/certificates/recreate": ("General",),
    "/ISAPI/Security/doubleVerification": ("General",),
    "/ISAPI/Security/doubleVerification/users": ("General",),
    "/ISAPI/Security/doubleVerification/users/<ID>": ("General",),
    "/ISAPI/Security/doubleVerification/UsersPermission/<ID>": ("General",),
    "/ISAPI/Security/email/parameter": ("General",),
    "/ISAPI/Security/emailCertification": ("General",),
    "/ISAPI/Security/illegalLoginLock": ("General",),
    "/ISAPI/Security/loginLinkNum": ("General",),
    "/ISAPI/Security/questionConfiguration": ("General",),
    "/ISAPI/Security/RTSPCertificate": ("General",),
    "/ISAPI/Security/serverCertificate/certificate": ("General",),
    "/ISAPI/Security/serverCertificate/certificates/<customID>": ("General",),
    "/ISAPI/Security/serverCertificate/certSignReq": ("General",),
    "/ISAPI/Security/serverCertificate/selfSignCert": ("General",),
    "/ISAPI/Security/UserPermission": ("General",),
    "/ISAPI/Security/UserPermission/<ID>": ("General", "Information Release"),
    "/ISAPI/Security/UserPermission/<ID>/localPermission": ("General",),
    "/ISAPI/Security/UserPermission/<ID>/remotePermission": ("General", "Information Release"),
    "/ISAPI/Security/UserPermission/anonymouslogin": ("General",),
    "/ISAPI/Security/users": ("General", "Information Release"),
    "/ISAPI/Security/users/<ID>": ("General", "Information Release"),
    "/ISAPI/Security/users/search": ("General", "Information Release"),
    "/ISAPI/Security/webCertificate": ("General",),
    "/ISAPI/SecurityCP/AlarmInCfg/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/AlarmOutCfg": ("Security Control",),
    "/ISAPI/SecurityCP/AlarmOutCfg/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/BasicParam/audioInOutCfg": ("Security Control",),
    "/ISAPI/SecurityCP/certificationStandard": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/armSchedule": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/card/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/curtainInfraredDetector/zone/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/deviceTime": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/eventRecord/channels/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/faultCheckCfg": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/glassBreakDetector/zone/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/indoorDualTechnologyDetector/zone/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/keypadFaultProcessCfg/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/magneticContact/zone/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/messageSendARC": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/messageSendCloud": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/messageSendDirect": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/messageSendMail/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/messageSendPhone/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/messageSendPhoneAnvanced/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/muteVoicePlanCFG": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/outputs": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/outputsModule": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/outputsModule/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/panicButton/zone/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/passiveInfraredDetector/zone/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/pircam/zone/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/PSTNCfg/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/publicSubSys/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/registerMode": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/remoteCtrl/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/signalStrengthDetection/mode": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/slimMagneticContact/zone/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/users": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/users/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/videoLinkage/channels/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/videoStrategy": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/wirelessSiren/<ID>/ctrl": ("Security Control",),
    "/ISAPI/SecurityCP/Configuration/zoneAlarmTimeFilter": ("Security Control",),
    "/ISAPI/SecurityCP/control/oneKeyAlarm": ("Security Control",),
    "/ISAPI/SecurityCP/control/outputs": ("Security Control",),
    "/ISAPI/SecurityCP/control/siren/<ID>": ("Security Control",),
    "/ISAPI/SecurityCP/control/systemFault": ("Security Control",),
    "/ISAPI/SecurityCP/ControlAlarmChan": ("Security Control",),
    "/ISAPI/SecurityCP/FileExport/pircam": ("Security Control",),
    "/ISAPI/SecurityCP/paceTest": ("Security Control",),
    "/ISAPI/SecurityCP/pircam/picture/channels/<ID>/mode": ("Security Control",),
    "/ISAPI/SecurityCP/ReportCenterCfg/<ID>": ("General",),
    "/ISAPI/SecurityCP/SetAlarmHostOut": ("Security Control",),
    "/ISAPI/SecurityCP/status/systemFault": ("Security Control",),
    "/ISAPI/SecurityCP/status/zones": ("Security Control",),
    "/ISAPI/SecurityCP/surroundEnvironmentCfg": ("Security Control",),
    "/ISAPI/SecurityCP/sysAutoCheckTimeCfg": ("Security Control",),
    "/ISAPI/SecurityCP/sysCheckManually": ("Security Control",),
    "/ISAPI/SecurityCP/videoBroadcast/customizeUpload": ("Security Control",),
    "/ISAPI/SecurityCP/videoFileUpload": ("Security Control",),
    "/ISAPI/SecurityCP/voicePrompt": ("Security Control",),
    "/ISAPI/Smart/AudioDetection/channels/<ID>": ("General",),
    "/ISAPI/Smart/FieldDetection/<ID>/regions": ("Intelligent Analysis",),
    "/ISAPI/Smart/FieldDetection/<ID>/regions/<ID>": ("Intelligent Analysis",),
    "/ISAPI/Smart/imageROI/channels": ("Traffic",),
    "/ISAPI/Smart/imageROI/channels/<ID>": ("Traffic",),
    "/ISAPI/Smart/imageROI/channels/<ID>/regions": ("Traffic",),
    "/ISAPI/Smart/imageROI/channels/<ID>/regions/<ID>": ("Traffic",),
    "/ISAPI/Smart/LineDetection/<ID>/lineItem": ("Intelligent Analysis",),
    "/ISAPI/Smart/LineDetection/<ID>/lineItem/<ID>": ("Intelligent Analysis",),
    "/ISAPI/Smart/RadarChannels/<ID>/radarFieldDetection": ("Intelligent Analysis",),
    "/ISAPI/Smart/RadarChannels/<ID>/radarFieldDetection/regions": ("Intelligent Analysis",),
    "/ISAPI/Smart/RadarChannels/<ID>/radarFieldDetection/regions/<regionID>": ("Intelligent Analysis",),
    "/ISAPI/Smart/RadarChannels/<ID>/radarLineDetection": ("Intelligent Analysis",),
    "/ISAPI/Smart/RadarChannels/<ID>/radarLineDetection/lineItems": ("Intelligent Analysis",),
    "/ISAPI/Smart/RadarChannels/<ID>/radarLineDetection/lineItems/<lineID>": ("Intelligent Analysis",),
    "/ISAPI/Smart/ROI/channels/<ID>": ("Traffic",),
    "/ISAPI/Smart/ROI/channels/<ID>/regions/<ID>": ("Traffic",),
    "/ISAPI/Smart/storageDetection/rwlock": ("General",),
    "/ISAPI/Snapshot/channels": ("General",),
    "/ISAPI/Snapshot/channels/<ID>": ("General",),
    "/ISAPI/Streaming/channels": ("General",),
    "/ISAPI/Streaming/channels/<ID>": ("General", "Metadata"),
    "/ISAPI/Streaming/channels/<ID>/metadata": ("Metadata",),
    "/ISAPI/Streaming/channels/<ID>/Metadata/<type>": ("Metadata",),
    "/ISAPI/Streaming/channels/<ID>/metadata/subscribeType": ("Metadata",),
    "/ISAPI/Streaming/channels/<ID>/regionClip": ("General",),
    "/ISAPI/Streaming/channels/<ID>/smartOverlap": ("General",),
    "/ISAPI/Streaming/encryption": ("General",),
    "/ISAPI/Streaming/encryption/secretKey": ("General",),
    "/ISAPI/System/activate": ("General",),
    "/ISAPI/System/Audio/AudioIn": ("General",),
    "/ISAPI/System/autoSwitch": ("General",),
    "/ISAPI/System/Bluetooth/ibeaconParam": ("General",),
    "/ISAPI/System/Board/<ID>/config": ("Display and Control",),
    "/ISAPI/System/Board/config": ("Display and Control",),
    "/ISAPI/System/channels/<ID>/vibrationDetection": ("General",),
    "/ISAPI/System/diagnosedData/parameter": ("General",),
    "/ISAPI/System/diagnosedData/server": ("General",),
    "/ISAPI/System/diagnosedData/server/test": ("General",),
    "/ISAPI/System/diagnosis": ("General",),
    "/ISAPI/System/discoveryMode": ("General",),
    "/ISAPI/System/exportLogToUSB/mode": ("General",),
    "/ISAPI/System/exportUSBLog": ("General",),
    "/ISAPI/System/factoryReset": ("General",),
    "/ISAPI/System/fileExport": ("General",),
    "/ISAPI/System/GPSCalibratation/channels/<ID>/points": ("General",),
    "/ISAPI/System/GPSCalibratation/channels/<ID>/points/<PID>": ("General",),
    "/ISAPI/System/GPSPTZCalibratation/channels/<ID>/calibratation": ("General",),
    "/ISAPI/System/GPSVerification/channels/<ID>/display": ("General",),
    "/ISAPI/System/GPSVerification/channels/<ID>/points": ("General",),
    "/ISAPI/System/GPSVerification/channels/<ID>/points/<ID>": ("General",),
    "/ISAPI/System/guardAgainstTheft": ("General",),
    "/ISAPI/System/installationAngleCalibration/channels/<ID>": ("General",),
    "/ISAPI/System/IO/outputs/<ID>": ("General",),
    "/ISAPI/System/IO/softInputs/<ID>": ("General",),
    "/ISAPI/System/keypadLock/config": ("Security Control",),
    "/ISAPI/System/laserOpticalAxis": ("General",),
    "/ISAPI/System/laserOpticalAxis/goto": ("General",),
    "/ISAPI/System/logServer/test": ("General",),
    "/ISAPI/System/moduleLock/config": ("Security Control",),
    "/ISAPI/System/moduleLock/unlockModule": ("Security Control",),
    "/ISAPI/System/Network/adaption": ("General",),
    "/ISAPI/System/Network/Bond/<ID>": ("General",),
    "/ISAPI/System/Network/channels/<ID>/buletooth/status": ("General",),
    "/ISAPI/System/Network/DDNS": ("General",),
    "/ISAPI/System/Network/DDNS/<ID>": ("General",),
    "/ISAPI/System/Network/Ehome": ("General",),
    "/ISAPI/System/Network/EZVIZ": ("General",),
    "/ISAPI/System/Network/EZVIZ/secretKey": ("General",),
    "/ISAPI/System/Network/EZVIZ/unbind": ("General",),
    "/ISAPI/System/Network/ftp": ("General",),
    "/ISAPI/System/Network/ftp/<ID>": ("General",),
    "/ISAPI/System/Network/ftp/test": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/discovery": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/dynamicHostName": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/ieee802.1x": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/ipAddress": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/link": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/NetworkMode": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/wireless": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/wirelessServer": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/wirelessServerStatus": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/wirelessStatus": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/WPS": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/WPS/AutoConnect": ("General",),
    "/ISAPI/System/Network/interfaces/<ID>/WPS/devicePinCodeUpdate": ("General",),
    "/ISAPI/System/Network/ipFilter": ("General",),
    "/ISAPI/System/Network/MACFilter": ("General",),
    "/ISAPI/System/Network/mailing": ("General",),
    "/ISAPI/System/Network/mailing/<ID>": ("General",),
    "/ISAPI/System/Network/mailing/test": ("General",),
    "/ISAPI/System/Network/pingtest": ("General",),
    "/ISAPI/System/Network/POE": ("General",),
    "/ISAPI/System/Network/SIP/<ID>/SIPInfo": ("General",),
    "/ISAPI/System/Network/SIP/<ID>/SIPInfo/multiInfo": ("General",),
    "/ISAPI/System/Network/SIP/voiceTalkCtrl/<ID>": ("General",),
    "/ISAPI/System/Network/SNMP": ("General",),
    "/ISAPI/System/Network/SNMP/advanced": ("General",),
    "/ISAPI/System/Network/SNMP/advanced/trapReceivers": ("General",),
    "/ISAPI/System/Network/SNMP/advanced/trapReceivers/<ID>": ("General",),
    "/ISAPI/System/Network/ssh": ("General",),
    "/ISAPI/System/Network/StaticRoute": ("General",),
    "/ISAPI/System/Network/telnetd": ("General",),
    "/ISAPI/System/Network/UPnP": ("General",),
    "/ISAPI/System/Network/UPnP/ports": ("General",),
    "/ISAPI/System/Network/UPnP/ports/<ID>": ("General",),
    "/ISAPI/System/Network/verificationCodeCheck": ("General",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>": ("General",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/dial": ("General",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/dialstatus": ("General",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/keepAlive": ("General",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/keepAlive/test": ("General",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/messageConfig": ("General",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/messageConfig/WhiteList": ("General",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/messageConfig/WhiteList/<ID>": ("General",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/schedule": ("General",),
    "/ISAPI/System/Network/WirelessDial/Interfaces/<ID>/trafficMonitor": ("General",),
    "/ISAPI/System/onlineUpgrade/deviceParameter": ("General",),
    "/ISAPI/System/onlineUpgrade/downloadPackage": ("General",),
    "/ISAPI/System/onlineUpgrade/downloadPackage/pause": ("General",),
    "/ISAPI/System/onlineUpgrade/downloadPackage/resume": ("General",),
    "/ISAPI/System/onlineUpgrade/ignoreCurrentVersion": ("General",),
    "/ISAPI/System/onlineUpgrade/upgradeWithoutDownload": ("General",),
    "/ISAPI/System/PictureServer": ("General", "Person-Based Access Control"),
    "/ISAPI/System/Serial/authentication": ("General",),
    "/ISAPI/System/Serial/ports/<ID>": ("General",),
    "/ISAPI/System/Serial/ports/command": ("General",),
    "/ISAPI/System/serialLogCfg": ("General",),
    "/ISAPI/System/shutdown": ("General",),
    "/ISAPI/System/Software/channels/<ID>": ("General",),
    "/ISAPI/System/SSDFileSystem/format": ("General",),
    "/ISAPI/System/SSDFileSystem/upgrade": ("General",),
    "/ISAPI/System/syncSignalOutput/<ID>": ("General",),
    "/ISAPI/System/time/localTime": ("General",),
    "/ISAPI/System/time/ntpServers": ("General",),
    "/ISAPI/System/time/ntpServers/<ID>": ("General",),
    "/ISAPI/System/time/ntpServers/test": ("General",),
    "/ISAPI/System/time/timeType": ("General",),
    "/ISAPI/System/unitConfig": ("General",),
    "/ISAPI/System/usb": ("General",),
    "/ISAPI/System/userLock/config": ("General",),
    "/ISAPI/System/userLock/unlockUser": ("General",),
    "/ISAPI/System/Video/inputs/channels": ("General",),
    "/ISAPI/System/Video/inputs/channels/<ID>": ("General",),
    "/ISAPI/System/Video/inputs/channels/<ID>/counting/posInfoOverlay": (
        "Intelligent Analysis",
        "People Counting",
    ),
    "/ISAPI/System/Video/inputs/channels/<ID>/heatMap/regions": (
        "Heat Map Application",
        "Intelligent Analysis",
    ),
    "/ISAPI/System/Video/inputs/channels/<ID>/heatMap/regions/<ID>": (
        "Heat Map Application",
        "Intelligent Analysis",
    ),
    "/ISAPI/System/Video/inputs/channels/<ID>/motionDetection/layout": ("General",),
    "/ISAPI/System/Video/inputs/channels/<ID>/motionDetection/layout/gridLayout": ("General",),
    "/ISAPI/System/Video/inputs/channels/<ID>/overlays/BatteryPowerOverlay": ("General",),
    "/ISAPI/System/Video/inputs/channels/<ID>/overlays/channelNameOverlay": ("General",),
    "/ISAPI/System/Video/inputs/channels/<ID>/overlays/dateTimeOverlay": ("General",),
    "/ISAPI/System/Video/inputs/channels/<ID>/overlays/text": ("General",),
    "/ISAPI/System/Video/inputs/channels/<ID>/overlays/text/<ID>": ("General",),
    "/ISAPI/System/Video/inputs/channels/<ID>/picInfoOverlap": ("Facial", "Intelligent Analysis"),
    "/ISAPI/System/Video/inputs/channels/<ID>/privacyMask/regions": ("General",),
    "/ISAPI/System/Video/inputs/channels/<ID>/privacyMask/regions/<ID>": ("General",),
    "/ISAPI/System/Video/inputs/channels/<ID>/VCAResource": ("General",),
    "/ISAPI/System/Video/inputs/channels/counting/collection": ("General",),
    "/ISAPI/System/Video/inputs/channels/counting/search": ("Intelligent Analysis", "People Counting"),
    "/ISAPI/System/Video/inputs/channels/heatMap/collection": ("General",),
    "/ISAPI/System/Video/inputs/OSDLanguage": ("General",),
    "/ISAPI/System/Video/outputs/channels/<ID>": ("General",),
    "/ISAPI/System/Video/outputs/PreviewSwitch": ("General",),
    "/ISAPI/System/wiresharkToUSB/mode": ("General",),
    "/ISAPI/System/workingstatus/chanStatus": ("General",),
    "/ISAPI/System/workingstatus/hdStatus": ("General",),
    "/ISAPI/System/zeroBiasCalibration/channels/<ID>": ("General",),
    "/ISAPI/Thermal/channels/<ID>/clickToThermometry/initialization": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/clickToThermometry/rules/<ID>": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/Correction": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/CorrectionParam": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/CorrectionParam/import": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/fireDetection/advanceParam": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/captureRatio": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/dredgerDetection/regions": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/dredgerDetection/regions/<ID>": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/goto": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/resetCount": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/shipFlowDetection/regions": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/shipFlowDetection/regions/<ID>": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/<SID>/shipsFunctionMode": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/shipsDetection/sceneTrace": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/streamParam": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/temperatureCorrect": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/thermalDataConversion": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/thermIntell": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/thermometry/<SID>/alarmRules/temperatureIntervalMeasurement": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/thermometry/pixelToPixelParam": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/thermometry/realTimethermometry/rules": ("Thermal",),
    "/ISAPI/Thermal/channels/<ID>/thermometry/realTimethermometry/rules/<RuleID>": ("Thermal",),
    "/ISAPI/Traffic/ANPR/alarmHttpPushProtocol": ("ANPR", "Traffic"),
    "/ISAPI/Traffic/channels/<ID>/addrInfo": ("Traffic",),
    "/ISAPI/Traffic/channels/<ID>/baseParam/<SID>": ("Traffic",),
    "/ISAPI/Traffic/channels/<ID>/CurVehicleDetectMode": ("ANPR", "Traffic"),
    "/ISAPI/Traffic/channels/<ID>/edfForceManualCapSwitch": ("Traffic",),
    "/ISAPI/Traffic/channels/<ID>/edfManualItsCap": ("Traffic",),
    "/ISAPI/Traffic/channels/<ID>/eventTrigger": ("ANPR", "Traffic"),
    "/ISAPI/Traffic/channels/<ID>/HVTVehicleDetects/<SID>": ("Traffic",),
    "/ISAPI/Traffic/channels/<ID>/licensePlateAuditData": ("ANPR", "Traffic"),
    "/ISAPI/Traffic/channels/<ID>/manualItsCap": ("Traffic",),
    "/ISAPI/Traffic/channels/<ID>/picParam": ("ANPR", "Traffic"),
    "/ISAPI/Traffic/channels/<ID>/picParam/capturePicOverlay/info": ("Traffic",),
    "/ISAPI/Traffic/channels/<ID>/picParam/capturePicOverlay/info/<ID>": ("Traffic",),
    "/ISAPI/Traffic/channels/<ID>/picParam/capturePicOverlays": ("Traffic",),
    "/ISAPI/Traffic/channels/<ID>/picParam/mergePicOverlays/info": ("Traffic",),
    "/ISAPI/Traffic/channels/<ID>/picParam/mergePicOverlays/info/<ID>": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/autoUpdateblackList": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/ChannelMatch": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/ChannelMatch/<ID>": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/ChannelMatch/config": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/dataOperation": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/FaceEvidence/config": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/FaceEvidence/FaceChannelMatch": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/FaceEvidence/FaceChannelMatch/<ID>": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/FaceEvidence/FaceChannelMatch/config": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/InputProxy/channels": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/InputProxy/channels/<ID>": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/InputProxy/channels/<ID>/basic": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/picModel": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/picRecInfo": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/RemoteHost/<ID>": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/RemoteHost/Statistics": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/RemoteHost/UploadCtrl": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/Section": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/Section/<ID>": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/Section/config": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/SlaveSystem/config/LcdCfg": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/SlaveSystem/config/PowerCfg": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/SlaveSystem/searchData/powerData": ("Traffic",),
    "/ISAPI/Traffic/ContentMgmt/Statistic/config": ("Traffic",),
    "/ISAPI/Traffic/dockStation/basicInfo": ("Traffic",),
    "/ISAPI/Traffic/dockStation/deviceManagement": ("Traffic",),
    "/ISAPI/Traffic/dockStation/deviceManagement/<ID>": ("Traffic",),
    "/ISAPI/Traffic/dockStation/information": ("Traffic",),
    "/ISAPI/Traffic/dockStation/personManagement": ("Traffic",),
    "/ISAPI/Traffic/dockStation/personManagement/<ID>": ("Traffic",),
    "/ISAPI/Traffic/dockStation/platformConfig/schedule": ("Traffic",),
    "/ISAPI/Traffic/dockStation/slot/open": ("Traffic",),
    "/ISAPI/Traffic/plateList": ("ANPR", "Traffic"),
    "/ISAPI/Traffic/signal": ("Traffic",),
    "/ISAPI/Traffic/upgradeByUSB": ("Traffic",),
}
"""The lines of products Hikvision documents each path for (``General``: every device), for
those documented so."""
