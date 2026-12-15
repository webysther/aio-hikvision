"""The event types of an access control log: an enum per major type, the minor types its members.

The identifiers are the devices' own (without ``MINOR_``, spelled as they are, typos included,
so they can be searched); each description is ours. Generated: do not edit by hand. The custom
types (0x900 to 0x93f, 0x500 to 0x53f) have no members.
"""

from __future__ import annotations

from enum import IntEnum
from typing import Final


class AcsAlarm(IntEnum):
    """Alarms of an access control log (major type 1)."""

    ALARMIN_SHORT_CIRCUIT = 0x400
    """The wire of an alarm zone shorted."""

    ALARMIN_BROKEN_CIRCUIT = 0x401
    """The wire of an alarm zone cut."""

    ALARMIN_EXCEPTION = 0x402
    """An alarm zone faulty otherwise."""

    ALARMIN_RESUME = 0x403
    """An alarm zone back to normal."""

    HOST_DESMANTLE_ALARM = 0x404
    """The device opened or taken off the wall."""

    HOST_DESMANTLE_RESUME = 0x405
    """The device closed or back on the wall."""

    CARD_READER_DESMANTLE_ALARM = 0x406
    """A card reader opened or taken off the wall."""

    CARD_READER_DESMANTLE_RESUME = 0x407
    """A card reader closed or back on the wall."""

    CASE_SENSOR_ALARM = 0x408
    """An alarm input triggered."""

    CASE_SENSOR_RESUME = 0x409
    """An alarm input back to normal."""

    STRESS_ALARM = 0x40A
    """Someone opened under duress (a duress card, code or finger)."""

    OFFLINE_ECENT_NEARLY_FULL = 0x40B
    """Little room left to keep events while offline."""

    CARD_MAX_AUTHENTICATE_FAIL = 0x40C
    """Too many failed card attempts in a row."""

    SD_CARD_FULL = 0x40D
    """The memory card is full."""

    LINKAGE_CAPTURE_PIC = 0x40E
    """A picture taken because an event asked for it."""

    SECURITY_MODULE_DESMANTLE_ALARM = 0x40F
    """The secure door control unit opened or taken off."""

    SECURITY_MODULE_DESMANTLE_RESUME = 0x410
    """The secure door control unit closed or back in place."""

    FIRE_IMPORT_SHORT_CIRCUIT = 0x415
    """The wire of the fire input shorted."""

    FIRE_IMPORT_BROKEN_CIRCUIT = 0x416
    """The wire of the fire input cut."""

    FIRE_IMPORT_RESUME = 0x417
    """The fire input back to normal."""

    FIRE_BUTTON_TRIGGER = 0x418
    """The fire button pressed."""

    FIRE_BUTTON_RESUME = 0x419
    """The fire button back to normal."""

    MAINTENANCE_BUTTON_TRIGGER = 0x41A
    """The maintenance button pressed."""

    MAINTENANCE_BUTTON_RESUME = 0x41B
    """The maintenance button back to normal."""

    EMERGENCY_BUTTON_TRIGGER = 0x41C
    """The panic button pressed."""

    EMERGENCY_BUTTON_RESUME = 0x41D
    """The panic button back to normal."""

    DISTRACT_CONTROLLER_ALARM = 0x41E
    """A distributed elevator controller opened or taken off."""

    DISTRACT_CONTROLLER_RESUME = 0x41F
    """A distributed elevator controller closed or back in place."""

    CHANNEL_CONTROLLER_DESMANTLE_ALARM = 0x422
    """A lane controller (turnstile) opened or taken off."""

    CHANNEL_CONTROLLER_DESMANTLE_RESUME = 0x423
    """A lane controller (turnstile) closed or back in place."""

    CHANNEL_CONTROLLER_FIRE_IMPORT_ALARM = 0x424
    """The fire input of a lane controller triggered."""

    CHANNEL_CONTROLLER_FIRE_IMPORT_RESUME = 0x425
    """The fire input of a lane controller back to normal."""

    PRINTER_OUT_OF_PAPER = 0x440
    """The printer has run out of paper."""

    LEGAL_EVENT_NEARLY_FULL = 0x442
    """Little room left to keep valid passes while offline."""


class AcsException(IntEnum):
    """Exceptions of an access control log (major type 2): the device's own faults."""

    NET_BROKEN = 0x27
    """The network went down."""

    RS485_DEVICE_ABNORMAL = 0x3A
    """A device on the RS-485 bus stopped answering."""

    RS485_DEVICE_REVERT = 0x3B
    """A device on the RS-485 bus answers again."""

    DEV_POWER_ON = 0x400
    """The device started."""

    DEV_POWER_OFF = 0x401
    """The device shut down."""

    WATCH_DOG_RESET = 0x402
    """The device restarted itself after hanging."""

    LOW_BATTERY = 0x403
    """The battery voltage is low."""

    BATTERY_RESUME = 0x404
    """The battery voltage is back to normal."""

    AC_OFF = 0x405
    """Mains power lost."""

    AC_RESUME = 0x406
    """Mains power back."""

    NET_RESUME = 0x407
    """The network is back."""

    FLASH_ABNORMAL = 0x408
    """Reading or writing the flash memory failed."""

    CARD_READER_OFFLINE = 0x409
    """A card reader stopped answering."""

    CAED_READER_RESUME = 0x40A
    """A card reader answers again."""

    INDICATOR_LIGHT_OFF = 0x40B
    """An indicator light went out."""

    INDICATOR_LIGHT_RESUME = 0x40C
    """An indicator light is back."""

    CHANNEL_CONTROLLER_OFF = 0x40D
    """A lane controller stopped answering."""

    CHANNEL_CONTROLLER_RESUME = 0x40E
    """A lane controller answers again."""

    SECURITY_MODULE_OFF = 0x40F
    """The secure door control unit stopped answering."""

    SECURITY_MODULE_RESUME = 0x410
    """The secure door control unit answers again."""

    BATTERY_ELECTRIC_LOW = 0x411
    """The battery is low (face recognition terminals)."""

    BATTERY_ELECTRIC_RESUME = 0x412
    """The battery is back to normal (face recognition terminals)."""

    LOCAL_CONTROL_NET_BROKEN = 0x413
    """A distributed access controller lost its network."""

    LOCAL_CONTROL_NET_RSUME = 0x414
    """A distributed access controller has its network back."""

    MASTER_RS485_LOOPNODE_BROKEN = 0x415
    """The master controller's RS-485 loop broke."""

    MASTER_RS485_LOOPNODE_RESUME = 0x416
    """The master controller's RS-485 loop is whole again."""

    LOCAL_CONTROL_OFFLINE = 0x417
    """A distributed access controller went offline."""

    LOCAL_CONTROL_RESUME = 0x418
    """A distributed access controller is online again."""

    LOCAL_DOWNSIDE_RS485_LOOPNODE_BROKEN = 0x419
    """A distributed controller's downstream RS-485 loop broke."""

    LOCAL_DOWNSIDE_RS485_LOOPNODE_RESUME = 0x41A
    """A distributed controller's downstream RS-485 loop is whole again."""

    DISTRACT_CONTROLLER_ONLINE = 0x41B
    """A distributed elevator controller is online."""

    DISTRACT_CONTROLLER_OFFLINE = 0x41C
    """A distributed elevator controller went offline."""

    ID_CARD_READER_NOT_CONNECT = 0x41D
    """The identity card reader is not connected."""

    ID_CARD_READER_RESUME = 0x41E
    """The identity card reader is connected again."""

    FINGER_PRINT_MODULE_NOT_CONNECT = 0x41F
    """The fingerprint module is not connected."""

    FINGER_PRINT_MODULE_RESUME = 0x420
    """The fingerprint module is connected again."""

    CAMERA_NOT_CONNECT = 0x421
    """The camera is not connected."""

    CAMERA_RESUME = 0x422
    """The camera is connected again."""

    COM_NOT_CONNECT = 0x423
    """A serial port is not connected."""

    COM_RESUME = 0x424
    """A serial port is connected again."""

    DEVICE_NOT_AUTHORIZE = 0x425
    """The device is not authorised."""

    PEOPLE_AND_ID_CARD_DEVICE_ONLINE = 0x426
    """A face recognition terminal is online."""

    PEOPLE_AND_ID_CARD_DEVICE_OFFLINE = 0x427
    """A face recognition terminal went offline."""

    LOCAL_LOGIN_LOCK = 0x428
    """Logging in on the device itself is locked."""

    LOCAL_LOGIN_UNLOCK = 0x429
    """Logging in on the device itself is unlocked."""

    SUBMARINEBACK_COMM_BREAK = 0x42A
    """The anti-passback server cannot be reached."""

    SUBMARINEBACK_COMM_RESUME = 0x42B
    """The anti-passback server is reachable again."""

    MOTOR_SENSOR_EXCEPTION = 0x42C
    """A motor or a sensor is faulty."""

    CAN_BUS_EXCEPTION = 0x42D
    """The CAN bus is faulty."""

    CAN_BUS_RESUME = 0x42E
    """The CAN bus is back to normal."""

    GATE_TEMPERATURE_OVERRUN = 0x42F
    """The gate's pedestal is too hot."""

    IR_EMITTER_EXCEPTION = 0x430
    """The active infrared intrusion detector is faulty."""

    IR_EMITTER_RESUME = 0x431
    """The active infrared intrusion detector is back to normal."""

    LAMP_BOARD_COMM_EXCEPTION = 0x432
    """The light board stopped answering."""

    LAMP_BOARD_COMM_RESUME = 0x433
    """The light board answers again."""

    IR_ADAPTOR_COMM_EXCEPTION = 0x434
    """The infrared adaptor stopped answering."""

    IR_ADAPTOR_COMM_RESUME = 0x435
    """The infrared adaptor answers again."""

    PRINTER_ONLINE = 0x436
    """The printer is online."""

    PRINTER_OFFLINE = 0x437
    """The printer went offline."""

    MODULE_4G_ONLINE = 0x438
    """The 4G module is online. Spelled ``MINOR_4G_MOUDLE_ONLINE`` by the devices."""

    MODULE_4G_OFFLINE = 0x439
    """The 4G module went offline. Spelled ``MINOR_4G_MOUDLE_OFFLINE`` by the devices."""

    AUXILIARY_BOARD_OFFLINE = 0x43C
    """The auxiliary board is disconnected."""

    AUXILIARY_BOARD_RESUME = 0x43D
    """The auxiliary board is connected again."""

    IDCARD_SECURITY_MOUDLE_EXCEPTION = 0x43E
    """The identity card security unit is faulty."""

    IDCARD_SECURITY_MOUDLE_RESUME = 0x43F
    """The identity card security unit is back to normal."""

    FP_PERIPHERAL_EXCEPTION = 0x440
    """The external fingerprint reader is faulty."""

    FP_PERIPHERAL_RESUME = 0x441
    """The external fingerprint reader is back to normal."""


class AcsOperation(IntEnum):
    """Operations of an access control log (major type 3): what was done to the device."""

    LOCAL_LOGIN = 0x50
    """Someone logged in on the device itself."""

    LOCAL_LOGOUT = 0x51
    """Someone logged out on the device itself."""

    LOCAL_UPGRADE = 0x5A
    """The firmware upgraded on the device itself."""

    REMOTE_LOGIN = 0x70
    """Someone logged in over the network."""

    REMOTE_LOGOUT = 0x71
    """Someone logged out over the network."""

    REMOTE_ARM = 0x79
    """Armed over the network."""

    REMOTE_DISARM = 0x7A
    """Disarmed over the network."""

    REMOTE_REBOOT = 0x7B
    """Restarted over the network."""

    REMOTE_UPGRADE = 0x7E
    """The firmware upgraded over the network."""

    REMOTE_CFGFILE_OUTPUT = 0x86
    """The configuration exported over the network."""

    REMOTE_CFGFILE_INTPUT = 0x87
    """A configuration imported over the network."""

    REMOTE_ALARMOUT_OPEN_MAN = 0xD6
    """An alarm output switched on by hand over the network."""

    REMOTE_ALARMOUT_CLOSE_MAN = 0xD7
    """An alarm output switched off by hand over the network."""

    REMOTE_OPEN_DOOR = 0x400
    """A door opened over the network."""

    REMOTE_CLOSE_DOOR = 0x401
    """A door closed (back to normal) over the network."""

    REMOTE_ALWAYS_OPEN = 0x402
    """A door held open over the network."""

    REMOTE_ALWAYS_CLOSE = 0x403
    """A door held closed over the network."""

    REMOTE_CHECK_TIME = 0x404
    """The clock set by hand over the network."""

    NTP_CHECK_TIME = 0x405
    """The clock set from a time server."""

    REMOTE_CLEAR_CARD = 0x406
    """Every card number cleared over the network."""

    REMOTE_RESTORE_CFG = 0x407
    """The defaults restored over the network."""

    ALARMIN_ARM = 0x408
    """An alarm zone armed."""

    ALARMIN_DISARM = 0x409
    """An alarm zone disarmed."""

    LOCAL_RESTORE_CFG = 0x40A
    """The defaults restored on the device itself."""

    REMOTE_CAPTURE_PIC = 0x40B
    """A picture taken on request over the network."""

    MOD_NET_REPORT_CFG = 0x40C
    """The network settings changed."""

    MOD_GPRS_REPORT_PARAM = 0x40D
    """The mobile data settings changed."""

    MOD_REPORT_GROUP_PARAM = 0x40E
    """The control centre settings changed."""

    UNLOCK_PASSWORD_OPEN_DOOR = 0x40F
    """The dismiss code entered."""

    AUTO_RENUMBER = 0x410
    """Numbers assigned again, automatically."""

    AUTO_COMPLEMENT_NUMBER = 0x411
    """Missing numbers filled in, automatically."""

    NORMAL_CFGFILE_INPUT = 0x412
    """A configuration file imported."""

    NORMAL_CFGFILE_OUTTPUT = 0x413
    """The configuration file exported."""

    CARD_RIGHT_INPUT = 0x414
    """Card permissions imported."""

    CARD_RIGHT_OUTTPUT = 0x415
    """Card permissions exported."""

    LOCAL_USB_UPGRADE = 0x416
    """The firmware upgraded from a USB drive."""

    REMOTE_VISITOR_CALL_LADDER = 0x417
    """A visitor called the elevator."""

    REMOTE_HOUSEHOLD_CALL_LADDER = 0x418
    """A resident called the elevator."""

    REMOTE_ACTUAL_GUARD = 0x419
    """Armed from afar."""

    REMOTE_ACTUAL_UNGUARD = 0x41A
    """Disarmed from afar."""

    REMOTE_CONTROL_NOT_CODE_OPER_FAILED = 0x41B
    """A keyfob that is not paired was refused."""

    REMOTE_CONTROL_CLOSE_DOOR = 0x41C
    """A door closed with a keyfob."""

    REMOTE_CONTROL_OPEN_DOOR = 0x41D
    """A door opened with a keyfob."""

    REMOTE_CONTROL_ALWAYS_OPEN_DOOR = 0x41E
    """A door held open with a keyfob."""

    M1_CARD_ENCRYPT_VERIFY_OPEN = 0x41F
    """Checking the encryption of M1 cards switched on."""

    M1_CARD_ENCRYPT_VERIFY_CLOSE = 0x420
    """Checking the encryption of M1 cards switched off."""

    NFC_FUNCTION_OPEN = 0x421
    """Opening with an NFC card switched on."""

    NFC_FUNCTION_CLOSE = 0x422
    """Opening with an NFC card switched off."""

    OFFLINE_DATA_OUTPUT = 0x423
    """The data collected offline exported."""

    CREATE_SSH_LINK = 0x42D
    """An SSH session opened."""

    CLOSE_SSH_LINK = 0x42E
    """An SSH session closed."""


class AcsEvent(IntEnum):
    """Events of an access control log (major type 5): passes, doors and their inputs."""

    LEGAL_CARD_PASS = 0x1
    """A valid card let through."""

    CARD_AND_PSW_PASS = 0x2
    """A card and its password let through."""

    CARD_AND_PSW_FAIL = 0x3
    """A card and its password refused."""

    CARD_AND_PSW_TIMEOUT = 0x4
    """A card's password not entered in time."""

    CARD_AND_PSW_OVER_TIME = 0x5
    """A card's password not entered in time (another code for it)."""

    CARD_NO_RIGHT = 0x6
    """A card without permission for this door."""

    CARD_INVALID_PERIOD = 0x7
    """A card used outside its schedule."""

    CARD_OUT_OF_DATE = 0x8
    """An expired card."""

    INVALID_CARD = 0x9
    """A card number the device does not know."""

    ANTI_SNEAK_FAIL = 0xA
    """Refused by anti-passback."""

    INTERLOCK_DOOR_NOT_CLOSE = 0xB
    """Refused: an interlocked door is still open."""

    NOT_BELONG_MULTI_GROUP = 0xC
    """A card outside the group of a multi-person check."""

    INVALID_MULTI_VERIFY_PERIOD = 0xD
    """A card outside the period of a multi-person check."""

    MULTI_VERIFY_SUPER_RIGHT_FAIL = 0xE
    """The super password of a multi-person check refused."""

    MULTI_VERIFY_REMOTE_RIGHT_FAIL = 0xF
    """The remote approval of a multi-person check refused."""

    MULTI_VERIFY_SUCCESS = 0x10
    """A multi-person check passed."""

    LEADER_CARD_OPEN_BEGIN = 0x11
    """Held open after the first card began."""

    LEADER_CARD_OPEN_END = 0x12
    """Held open after the first card ended."""

    ALWAYS_OPEN_BEGIN = 0x13
    """A door held open from now."""

    ALWAYS_OPEN_END = 0x14
    """A door no longer held open."""

    LOCK_OPEN = 0x15
    """A door's lock opened."""

    LOCK_CLOSE = 0x16
    """A door's lock closed."""

    DOOR_BUTTON_PRESS = 0x17
    """An exit button pressed."""

    DOOR_BUTTON_RELEASE = 0x18
    """An exit button released."""

    DOOR_OPEN_NORMAL = 0x19
    """A door's contact says it opened."""

    DOOR_CLOSE_NORMAL = 0x1A
    """A door's contact says it closed."""

    DOOR_OPEN_ABNORMAL = 0x1B
    """A door opened while locked (forced)."""

    DOOR_OPEN_TIMEOUT = 0x1C
    """A door left open past its time."""

    ALARMOUT_ON = 0x1D
    """An alarm output switched on."""

    ALARMOUT_OFF = 0x1E
    """An alarm output switched off."""

    ALWAYS_CLOSE_BEGIN = 0x1F
    """A door held closed from now."""

    ALWAYS_CLOSE_END = 0x20
    """A door no longer held closed."""

    MULTI_VERIFY_NEED_REMOTE_OPEN = 0x21
    """A multi-person check waits for a remote opening."""

    MULTI_VERIFY_SUPERPASSWD_VERIFY_SUCCESS = 0x22
    """The super password of a multi-person check accepted."""

    MULTI_VERIFY_REPEAT_VERIFY = 0x23
    """The same person checked twice in a multi-person check."""

    MULTI_VERIFY_TIMEOUT = 0x24
    """A multi-person check not completed in time."""

    DOORBELL_RINGING = 0x25
    """The doorbell rang."""

    FINGERPRINT_COMPARE_PASS = 0x26
    """A fingerprint matched."""

    FINGERPRINT_COMPARE_FAIL = 0x27
    """A fingerprint did not match."""

    CARD_FINGERPRINT_VERIFY_PASS = 0x28
    """A card and a fingerprint let through."""

    CARD_FINGERPRINT_VERIFY_FAIL = 0x29
    """A card and a fingerprint refused."""

    CARD_FINGERPRINT_VERIFY_TIMEOUT = 0x2A
    """A card's fingerprint not given in time."""

    CARD_FINGERPRINT_PASSWD_VERIFY_PASS = 0x2B
    """A card, a fingerprint and a password let through."""

    CARD_FINGERPRINT_PASSWD_VERIFY_FAIL = 0x2C
    """A card, a fingerprint and a password refused."""

    CARD_FINGERPRINT_PASSWD_VERIFY_TIMEOUT = 0x2D
    """A card, a fingerprint and a password not all given in time."""

    FINGERPRINT_PASSWD_VERIFY_PASS = 0x2E
    """A fingerprint and a password let through."""

    FINGERPRINT_PASSWD_VERIFY_FAIL = 0x2F
    """A fingerprint and a password refused."""

    FINGERPRINT_PASSWD_VERIFY_TIMEOUT = 0x30
    """A fingerprint's password not entered in time."""

    FINGERPRINT_INEXISTENCE = 0x31
    """A fingerprint the device does not know."""

    CARD_PLATFORM_VERIFY = 0x32
    """A card checked by the management platform."""

    CALL_CENTER = 0x33
    """A call to the management centre."""

    FIRE_RELAY_TURN_ON_DOOR_ALWAYS_OPEN = 0x34
    """The fire relay closed: the door held open."""

    FIRE_RELAY_RECOVER_DOOR_RECOVER_NORMAL = 0x35
    """The fire relay opened: the door back to normal."""

    FACE_AND_FP_VERIFY_PASS = 0x36
    """A face and a fingerprint let through."""

    FACE_AND_FP_VERIFY_FAIL = 0x37
    """A face and a fingerprint refused."""

    FACE_AND_FP_VERIFY_TIMEOUT = 0x38
    """A face and a fingerprint not shown in time."""

    FACE_AND_PW_VERIFY_PASS = 0x39
    """A face and a password let through."""

    FACE_AND_PW_VERIFY_FAIL = 0x3A
    """A face and a password refused."""

    FACE_AND_PW_VERIFY_TIMEOUT = 0x3B
    """A face and a password not shown in time."""

    FACE_AND_CARD_VERIFY_PASS = 0x3C
    """A face and a card let through."""

    FACE_AND_CARD_VERIFY_FAIL = 0x3D
    """A face and a card refused."""

    FACE_AND_CARD_VERIFY_TIMEOUT = 0x3E
    """A face and a card not shown in time."""

    FACE_AND_PW_AND_FP_VERIFY_PASS = 0x3F
    """A face, a password and a fingerprint let through."""

    FACE_AND_PW_AND_FP_VERIFY_FAIL = 0x40
    """A face, a password and a fingerprint refused."""

    FACE_AND_PW_AND_FP_VERIFY_TIMEOUT = 0x41
    """A face, a password and a fingerprint not shown in time."""

    FACE_CARD_AND_FP_VERIFY_PASS = 0x42
    """A face, a card and a fingerprint let through."""

    FACE_CARD_AND_FP_VERIFY_FAIL = 0x43
    """A face, a card and a fingerprint refused."""

    FACE_CARD_AND_FP_VERIFY_TIMEOUT = 0x44
    """A face, a card and a fingerprint not shown in time."""

    EMPLOYEENO_AND_FP_VERIFY_PASS = 0x45
    """An employee number and a fingerprint let through."""

    EMPLOYEENO_AND_FP_VERIFY_FAIL = 0x46
    """An employee number and a fingerprint refused."""

    EMPLOYEENO_AND_FP_VERIFY_TIMEOUT = 0x47
    """An employee number's fingerprint not given in time."""

    EMPLOYEENO_AND_FP_AND_PW_VERIFY_PASS = 0x48
    """An employee number, a fingerprint and a password let through."""

    EMPLOYEENO_AND_FP_AND_PW_VERIFY_FAIL = 0x49
    """An employee number, a fingerprint and a password refused."""

    EMPLOYEENO_AND_FP_AND_PW_VERIFY_TIMEOUT = 0x4A
    """An employee number, a fingerprint and a password not all given in time."""

    FACE_VERIFY_PASS = 0x4B
    """A face let through."""

    FACE_VERIFY_FAIL = 0x4C
    """A face refused."""

    EMPLOYEENO_AND_FACE_VERIFY_PASS = 0x4D
    """An employee number and a face let through."""

    EMPLOYEENO_AND_FACE_VERIFY_FAIL = 0x4E
    """An employee number and a face refused."""

    EMPLOYEENO_AND_FACE_VERIFY_TIMEOUT = 0x4F
    """An employee number's face not shown in time."""

    FACE_RECOGNIZE_FAIL = 0x50
    """A face could not be recognised."""

    FIRSTCARD_AUTHORIZE_BEGIN = 0x51
    """The first card's authorisation began."""

    FIRSTCARD_AUTHORIZE_END = 0x52
    """The first card's authorisation ended."""

    DOORLOCK_INPUT_SHORT_CIRCUIT = 0x53
    """The wire of a lock's input shorted."""

    DOORLOCK_INPUT_BROKEN_CIRCUIT = 0x54
    """The wire of a lock's input cut."""

    DOORLOCK_INPUT_EXCEPTION = 0x55
    """A lock's input faulty otherwise."""

    DOORCONTACT_INPUT_SHORT_CIRCUIT = 0x56
    """The wire of a door contact shorted."""

    DOORCONTACT_INPUT_BROKEN_CIRCUIT = 0x57
    """The wire of a door contact cut."""

    DOORCONTACT_INPUT_EXCEPTION = 0x58
    """A door contact's input faulty otherwise."""

    OPENBUTTON_INPUT_SHORT_CIRCUIT = 0x59
    """The wire of an exit button shorted."""

    OPENBUTTON_INPUT_BROKEN_CIRCUIT = 0x5A
    """The wire of an exit button cut."""

    OPENBUTTON_INPUT_EXCEPTION = 0x5B
    """An exit button's input faulty otherwise."""

    DOORLOCK_OPEN_EXCEPTION = 0x5C
    """A lock opened in an unexpected way."""

    DOORLOCK_OPEN_TIMEOUT = 0x5D
    """A lock left open past its time."""

    FIRSTCARD_OPEN_WITHOUT_AUTHORIZE = 0x5E
    """A first card that is not authorised could not open."""

    CALL_LADDER_RELAY_BREAK = 0x5F
    """The elevator call relay opened."""

    CALL_LADDER_RELAY_CLOSE = 0x60
    """The elevator call relay closed."""

    AUTO_KEY_RELAY_BREAK = 0x61
    """The automatic button relay opened."""

    AUTO_KEY_RELAY_CLOSE = 0x62
    """The automatic button relay closed."""

    KEY_CONTROL_RELAY_BREAK = 0x63
    """The button relay opened."""

    KEY_CONTROL_RELAY_CLOSE = 0x64
    """The button relay closed."""

    EMPLOYEENO_AND_PW_PASS = 0x65
    """An employee number and a password let through."""

    EMPLOYEENO_AND_PW_FAIL = 0x66
    """An employee number and a password refused."""

    EMPLOYEENO_AND_PW_TIMEOUT = 0x67
    """An employee number's password not entered in time."""

    HUMAN_DETECT_FAIL = 0x68
    """No living person found in front of the camera."""

    PEOPLE_AND_ID_CARD_COMPARE_PASS = 0x69
    """A person matched their identity card."""

    PEOPLE_AND_ID_CARD_COMPARE_FAIL = 0x70
    """A person did not match their identity card."""

    CERTIFICATE_BLOCKLIST = 0x71
    """A person on the blocklist."""

    LEGAL_MESSAGE = 0x72
    """A valid message."""

    ILLEGAL_MESSAGE = 0x73
    """A message that is not valid."""

    DOOR_OPEN_OR_DORMANT_FAIL = 0x75
    """Refused: the door is held closed or asleep."""

    AUTH_PLAN_DORMANT_FAIL = 0x76
    """Refused: the check's schedule is asleep."""

    CARD_ENCRYPT_VERIFY_FAIL = 0x77
    """A card's encryption did not check out."""

    SUBMARINEBACK_REPLY_FAIL = 0x78
    """The anti-passback server did not answer."""

    DOOR_OPEN_OR_DORMANT_OPEN_FAIL = 0x82
    """An exit button refused: the door is held closed or asleep."""

    DOOR_OPEN_OR_DORMANT_LINKAGE_OPEN_FAIL = 0x84
    """An opening by linkage refused: the door is held closed or asleep."""

    TRAILING = 0x85
    """Someone followed another person through (tailgating)."""

    REVERSE_ACCESS = 0x86
    """Someone passed the wrong way."""

    FORCE_ACCESS = 0x87
    """Someone forced the way through."""

    CLIMBING_OVER_GATE = 0x88
    """Someone climbed over the gate."""

    PASSING_TIMEOUT = 0x89
    """Someone took too long to pass."""

    INTRUSION_ALARM = 0x8A
    """Someone entered without passing a check."""

    FREE_GATE_PASS_NOT_AUTH = 0x8B
    """A check failed while passing is free."""

    DROP_ARM_BLOCK = 0x8C
    """The barrier arm is blocked."""

    DROP_ARM_BLOCK_RESUME = 0x8D
    """The barrier arm is free again."""

    LOCAL_FACE_MODELING_FAIL = 0x8E
    """A face could not be enrolled on the device itself."""

    STAY_EVENT = 0x8F
    """Someone stayed in the passage."""

    PASSWORD_MISMATCH = 0x97
    """A password that does not match."""

    EMPLOYEE_NO_NOT_EXIST = 0x98
    """An employee number the device does not know."""

    COMBINED_VERIFY_PASS = 0x99
    """A combined check passed."""

    COMBINED_VERIFY_TIMEOUT = 0x9A
    """A combined check not completed in time."""

    VERIFY_MODE_MISMATCH = 0x9B
    """A way of checking this door does not accept."""

    INFORMAL_MIFARE_CARD_VERIFY_FAIL = 0xA2
    """Refused: a Mifare card that is not valid."""

    CPU_CARD_ENCRYPT_VERIFY_FAIL = 0xA3
    """A CPU card's encryption did not check out."""

    NFC_DISABLE_VERIFY_FAIL = 0xA4
    """Refused: NFC cards are switched off."""

    EM_CARD_RECOGNIZE_NOT_ENABLED = 0xA8
    """An EM card while reading them is switched off."""

    M1_CARD_RECOGNIZE_NOT_ENABLED = 0xA9
    """An M1 card while reading them is switched off."""

    CPU_CARD_RECOGNIZE_NOT_ENABLED = 0xAA
    """A CPU card while reading them is switched off."""

    ID_CARD_RECOGNIZE_NOT_ENABLED = 0xAB
    """An identity card while reading them is switched off."""

    CARD_SET_SECRET_KEY_FAIL = 0xAC
    """Writing the key to a card failed."""

    LOCAL_UPGRADE_FAIL = 0xAD
    """Upgrading on the device itself failed."""

    REMOTE_UPGRADE_FAIL = 0xAE
    """Upgrading over the network failed."""

    REMOTE_EXTEND_MODULE_UPGRADE_SUCC = 0xAF
    """An extension module upgraded over the network."""

    REMOTE_EXTEND_MODULE_UPGRADE_FAIL = 0xB0
    """Upgrading an extension module over the network failed."""

    REMOTE_FINGER_PRINT_MODULE_UPGRADE_SUCC = 0xB1
    """The fingerprint module upgraded over the network."""

    REMOTE_FINGER_PRINT_MODULE_UPGRADE_FAIL = 0xB2
    """Upgrading the fingerprint module over the network failed."""

    DYNAMICCODE_VERIFY_PASS = 0xB3
    """A one-time code let through."""

    DYNAMICCODE_VERIFY_FAIL = 0xB4
    """A one-time code refused."""

    PASSWD_VERIFY_PASS = 0xB5
    """A password let through."""

    FULL_STAFF = 0xC1
    """The place is above 90% of its capacity."""


AcsCode = AcsAlarm | AcsException | AcsOperation | AcsEvent
"""A minor type of any major type."""

MAJORS: Final[dict[int, type[AcsCode]]] = {1: AcsAlarm, 2: AcsException, 3: AcsOperation, 5: AcsEvent}
"""Each major type's enum, by its value."""


def acs_code(major: int, minor: int) -> AcsCode | None:
    """Return the member of an entry's major and minor type; None for a code without a name here."""
    enum = MAJORS.get(major)
    if enum is None:
        return None
    try:
        return enum(minor)
    except ValueError:
        return None
