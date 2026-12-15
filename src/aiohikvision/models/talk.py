"""The codecs of a device's two-way audio through the cloud."""

from __future__ import annotations

from aiohikvision.models._coded import CodedEnum, coded


@coded(
    G722=0,
    G711_ULAW=1,
    G711_ALAW=2,
    G723=3,
    MP1L2=4,
    MP2L2=5,
    G726=6,
    AAC=7,
    G726_A=8,
    G726_16=9,
    G729=10,
    ADPCM=11,
    AMR_NB=12,
    RAW_DATA8=13,
    RAW_UDATA16=14,
    MP2L2_32=15,
    MP2L2_64=16,
    AAC_32=17,
    AAC_64=18,
    OPUS_8=19,
    OPUS_16=20,
    OPUS_48=21,
    G729_A=22,
    G729_B=23,
    PCM=24,
    MP3=25,
    AC3=26,
    G726_32=27,
    RAW=99,
)
class TalkCodec(CodedEnum):
    """The codec of a talk. The text is the cloud's own spelling, and the code its number."""

    G722 = "G722"
    G711_ULAW = "G711_MU"
    """G.711 µ-law, what most devices speak."""
    G711_ALAW = "G711_A"
    G723 = "G723"
    MP1L2 = "MP1L2"
    MP2L2 = "MP2L2"
    G726 = "G726"
    AAC = "AAC"
    G726_A = "G726_A"
    G726_16 = "G726_16"
    G729 = "G729"
    ADPCM = "ADPCM"
    AMR_NB = "AMR_NB"
    RAW_DATA8 = "RAW_DATA8"
    RAW_UDATA16 = "RAW_UDATA16"
    MP2L2_32 = "MP2L2_32"
    MP2L2_64 = "MP2L2_64"
    AAC_32 = "AAC_32"
    AAC_64 = "AAC_64"
    OPUS_8 = "OPUS_8"
    OPUS_16 = "OPUS_16"
    OPUS_48 = "OPUS_48"
    G729_A = "G729_A"
    G729_B = "G729_B"
    PCM = "PCM"
    MP3 = "MP3"
    AC3 = "AC3"
    G726_32 = "G726_32"
    RAW = "RAW"
