# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/webysther/aio-hikvision/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                               |    Stmts |     Miss |   Branch |   BrPart |   Cover |   Missing |
|--------------------------------------------------- | -------: | -------: | -------: | -------: | ------: | --------: |
| src/aiohikvision/\_\_init\_\_.py                   |       33 |        0 |        2 |        0 |    100% |           |
| src/aiohikvision/\_\_main\_\_.py                   |      115 |        0 |       28 |        0 |    100% |           |
| src/aiohikvision/\_extras.py                       |       19 |        0 |        4 |        0 |    100% |           |
| src/aiohikvision/auth/\_\_init\_\_.py              |        0 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/auth/digest.py                    |      120 |       16 |       22 |        8 |     83% |50, 75, 83, 96-98, 102, 107, 111, 142, 171, 189, 194, 204, 206, 207-\>209, 216 |
| src/aiohikvision/behaviours/\_\_init\_\_.py        |       75 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/behaviours/rules.py               |      166 |        0 |       46 |        0 |    100% |           |
| src/aiohikvision/client.py                         |       31 |        0 |        4 |        0 |    100% |           |
| src/aiohikvision/device.py                         |       66 |        0 |        4 |        0 |    100% |           |
| src/aiohikvision/errors.py                         |       11 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/isapi/\_\_init\_\_.py             |        2 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/isapi/wire/\_\_init\_\_.py        |        0 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/isapi/wire/anonymize.py           |       42 |        0 |        8 |        0 |    100% |           |
| src/aiohikvision/isapi/wire/faults.py              |      120 |        4 |       32 |        2 |     96% |169-170, 191, 224 |
| src/aiohikvision/isapi/wire/feed.py                |      596 |       24 |      158 |       16 |     94% |146, 159-\>157, 237, 328-329, 381-384, 386, 400-\>399, 479, 482-485, 487, 581, 765-\>769, 778, 804-808, 880, 892-\>897, 902, 906-\>910, 930-\>954 |
| src/aiohikvision/isapi/wire/link.py                |      519 |       35 |      142 |       15 |     92% |98, 137-139, 167, 334, 338, 340, 350, 492, 511, 535, 606, 637, 733, 735, 737, 744, 758, 785-787, 796-797, 800, 811, 813, 843-846, 850, 872, 878, 883 |
| src/aiohikvision/isapi/wire/scrub.py               |       64 |        3 |       12 |        1 |     95% |111, 121-122, 147-\>149 |
| src/aiohikvision/isapi/wire/xmlview.py             |      179 |        9 |       64 |        8 |     92% |39, 42-44, 74, 131-132, 171-\>173, 232-\>226, 234-\>232, 240-\>226, 270, 290 |
| src/aiohikvision/media/\_\_init\_\_.py             |        0 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/media/g711.py                     |       30 |        0 |        2 |        0 |    100% |           |
| src/aiohikvision/media/program\_stream.py          |       62 |        0 |       14 |        0 |    100% |           |
| src/aiohikvision/media/webcodecs.py                |       90 |        0 |       14 |        0 |    100% |           |
| src/aiohikvision/models/\_\_init\_\_.py            |        0 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/models/\_coded.py                 |       24 |        0 |        4 |        0 |    100% |           |
| src/aiohikvision/models/capabilities.py            |       79 |        0 |       12 |        0 |    100% |           |
| src/aiohikvision/models/detections.py              |       32 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/models/events.py                  |       31 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/models/firmware.py                |       27 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/models/identity.py                |       30 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/models/io.py                      |       21 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/models/media.py                   |       55 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/models/settings.py                |       46 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/models/streaming.py               |      107 |        0 |        4 |        0 |    100% |           |
| src/aiohikvision/models/system.py                  |       83 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/parsers/\_\_init\_\_.py           |        2 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/parsers/capabilities.py           |        9 |        0 |        2 |        0 |    100% |           |
| src/aiohikvision/parsers/detections.py             |        9 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/parsers/events.py                 |       13 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/parsers/identity.py               |       19 |        0 |        4 |        0 |    100% |           |
| src/aiohikvision/parsers/ids.py                    |       11 |        2 |        0 |        0 |     82% |    14, 19 |
| src/aiohikvision/parsers/io.py                     |       36 |        3 |       10 |        0 |     89% |     64-66 |
| src/aiohikvision/parsers/media.py                  |       72 |        1 |        8 |        1 |     98% |        49 |
| src/aiohikvision/parsers/streaming.py              |       29 |        0 |        8 |        0 |    100% |           |
| src/aiohikvision/parsers/system.py                 |       80 |        0 |       14 |        0 |    100% |           |
| src/aiohikvision/parsers/vocabulary.py             |       48 |        2 |        2 |        1 |     94% |  107, 113 |
| src/aiohikvision/patterns/\_\_init\_\_.py          |        2 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/patterns/door\_station.py         |       15 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/patterns/events.py                |       92 |        0 |       26 |        0 |    100% |           |
| src/aiohikvision/patterns/hikvision.py             |      206 |        0 |       22 |        0 |    100% |           |
| src/aiohikvision/report.py                         |       90 |        0 |        2 |        0 |    100% |           |
| src/aiohikvision/rtp/\_\_init\_\_.py               |        2 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/rtp/feedback.py                   |       20 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/rtp/pacing.py                     |      144 |        3 |       30 |        4 |     96% |207, 226-\>exit, 245, 260 |
| src/aiohikvision/rtp/packets.py                    |       82 |        0 |       14 |        0 |    100% |           |
| src/aiohikvision/rtp/receiver.py                   |       53 |        0 |       12 |        0 |    100% |           |
| src/aiohikvision/rtp/video.py                      |      115 |        0 |       32 |        0 |    100% |           |
| src/aiohikvision/rtsp/\_\_init\_\_.py              |        2 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/rtsp/live.py                      |      280 |        0 |       90 |        0 |    100% |           |
| src/aiohikvision/rtsp/source.py                    |       96 |        0 |       16 |        0 |    100% |           |
| src/aiohikvision/services/\_\_init\_\_.py          |        2 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/services/\_switch.py              |       11 |        0 |        2 |        0 |    100% |           |
| src/aiohikvision/services/crypto.py                |      186 |       14 |       72 |       13 |     89% |31, 33, 35, 84, 126, 129, 133, 136, 167-\>exit, 184, 188-189, 211, 269-270 |
| src/aiohikvision/services/detections.py            |       77 |       10 |       32 |        7 |     84% |39-\>37, 41, 74, 76, 80, 97-98, 112-113, 122-123 |
| src/aiohikvision/services/events.py                |      101 |        0 |       24 |        0 |    100% |           |
| src/aiohikvision/services/health.py                |       72 |        4 |       20 |        0 |     96% |54-55, 127-128 |
| src/aiohikvision/services/intercom/\_\_init\_\_.py |      159 |        0 |       14 |        0 |    100% |           |
| src/aiohikvision/services/intercom/\_json.py       |       15 |        0 |        6 |        0 |    100% |           |
| src/aiohikvision/services/intercom/access\_log.py  |      330 |       27 |       68 |       10 |     90% |338, 432, 436, 451, 454-455, 512-516, 543-544, 547, 550, 570-\>578, 576, 605-\>614, 646-656, 667-\>669 |
| src/aiohikvision/services/intercom/call\_status.py |       10 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/services/intercom/caller.py       |       33 |        0 |        2 |        0 |    100% |           |
| src/aiohikvision/services/intercom/capabilities.py |       64 |        3 |       24 |        4 |     92% |50-\>60, 51-\>56, 54-\>56, 57, 119-120 |
| src/aiohikvision/services/intercom/door\_mode.py   |       19 |        0 |        2 |        0 |    100% |           |
| src/aiohikvision/services/intercom/inputs.py       |       23 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/services/intercom/outputs.py      |       23 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/services/intercom/overview.py     |      120 |        0 |       10 |        0 |    100% |           |
| src/aiohikvision/services/intercom/people.py       |      209 |        0 |       44 |        0 |    100% |           |
| src/aiohikvision/services/intercom/pins.py         |       76 |        0 |       20 |        0 |    100% |           |
| src/aiohikvision/services/intercom/ringback.py     |      109 |        0 |       22 |        0 |    100% |           |
| src/aiohikvision/services/intercom/screen.py       |      178 |        0 |       22 |        0 |    100% |           |
| src/aiohikvision/services/intercom/talk.py         |      125 |        4 |       30 |        8 |     92% |62, 66-\>63, 68, 77, 149-\>152, 166, 168-\>exit, 203-\>205 |
| src/aiohikvision/services/intercom/voip.py         |      117 |        0 |       26 |        0 |    100% |           |
| src/aiohikvision/services/io.py                    |       16 |        2 |        0 |        0 |     88% |     67-68 |
| src/aiohikvision/services/linkage.py               |       65 |       20 |       20 |        3 |     64% |40, 48-64, 70, 78-82, 105 |
| src/aiohikvision/services/media.py                 |      216 |       37 |       52 |        7 |     79% |94, 141-142, 192-193, 197, 204, 212-213, 235, 240-241, 243-\>245, 246, 388, 442-459, 471-475 |
| src/aiohikvision/services/privacy.py               |       69 |        5 |       14 |        4 |     89% |73, 111-112, 118-\>120, 123-124 |
| src/aiohikvision/services/scrambling.py            |        5 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/services/settings/\_\_init\_\_.py |       85 |        0 |       22 |        0 |    100% |           |
| src/aiohikvision/services/settings/access.py       |       46 |        0 |       12 |        0 |    100% |           |
| src/aiohikvision/services/settings/audio.py        |       58 |        0 |       24 |        0 |    100% |           |
| src/aiohikvision/services/settings/backlight.py    |       41 |        0 |       10 |        0 |    100% |           |
| src/aiohikvision/services/settings/buttons.py      |       41 |        0 |       10 |        0 |    100% |           |
| src/aiohikvision/services/settings/calls.py        |       42 |        0 |       16 |        0 |    100% |           |
| src/aiohikvision/services/settings/doors.py        |       60 |        0 |       16 |        0 |    100% |           |
| src/aiohikvision/services/settings/image.py        |       65 |        6 |       30 |        4 |     89% |133, 150-\>152, 153, 160, 180, 214-215 |
| src/aiohikvision/services/settings/motion.py       |       49 |        0 |       16 |        0 |    100% |           |
| src/aiohikvision/services/settings/overlays.py     |       40 |        0 |       14 |        0 |    100% |           |
| src/aiohikvision/services/settings/park.py         |       90 |       27 |       34 |        8 |     65% |62-63, 73-\>75, 75-\>78, 78-\>83, 83-\>86, 95, 99, 102-\>97, 119-\>121, 126-140, 149-154, 164-165, 173-176 |
| src/aiohikvision/services/settings/priority.py     |       65 |        0 |       22 |        0 |    100% |           |
| src/aiohikvision/services/settings/screen.py       |       68 |        0 |       20 |        0 |    100% |           |
| src/aiohikvision/services/settings/signals.py      |       74 |       20 |       26 |        3 |     75% |74-75, 110, 113-\>123, 118-\>117, 159, 167-168, 176, 186-187, 197-198, 203, 208, 223-227, 241-242 |
| src/aiohikvision/services/settings/speaker.py      |       47 |       13 |       16 |        4 |     70% |40-41, 52, 57, 66, 72-\>68, 83-87, 97-98, 106 |
| src/aiohikvision/services/settings/streams.py      |       82 |        0 |       20 |        0 |    100% |           |
| src/aiohikvision/services/storage.py               |        6 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/services/streaming.py             |       89 |        0 |       24 |        0 |    100% |           |
| src/aiohikvision/services/system.py                |       19 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/services/write.py                 |       73 |        1 |       28 |        1 |     98% |       124 |
| src/aiohikvision/sip/\_\_init\_\_.py               |        2 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/sip/call\_video.py                |       43 |        0 |       18 |        0 |    100% |           |
| src/aiohikvision/sip/calls.py                      |      404 |        0 |      122 |        0 |    100% |           |
| src/aiohikvision/sip/messages.py                   |       18 |        0 |        2 |        0 |    100% |           |
| src/aiohikvision/sip/profiles.py                   |       17 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/sip/registrar.py                  |       96 |        1 |       30 |        2 |     98% |141, 146-\>150 |
| src/aiohikvision/sip/transport.py                  |       35 |        0 |        8 |        0 |    100% |           |
| src/aiohikvision/sip/video.py                      |       84 |        0 |       14 |        0 |    100% |           |
| src/aiohikvision/sip/video\_options.py             |       28 |        0 |        0 |        0 |    100% |           |
| src/aiohikvision/sip/video\_pyav.py                |      191 |        0 |       58 |        0 |    100% |           |
| **TOTAL**                                          | **8890** |  **296** | **2006** |  **134** | **96%** |           |


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/webysther/aio-hikvision/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/webysther/aio-hikvision/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2Fwebysther%2Faio-hikvision%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/webysther/aio-hikvision/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.