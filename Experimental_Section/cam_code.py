import time
from picamera2 import Picamera2

IMG_DIR = "img/"
verbose = True

picam2 = Picamera2()

config = picam2.create_still_configuration(
    main={"format": "RGB888"},
    raw={},
    controls={
        "AeEnable": False,
        "AwbEnable": False,  # Let AWB calibrate during startup
        "ExposureTime": 30,
        "AnalogueGain": 10.0,
        "ColourGains": (2.0, 1.5),
        "Contrast": 1.0,
    }
)
picam2.configure(config)
picam2.start()

# Flush buffers so AWB settles on current daylight
for _ in range(10):
    meta = picam2.capture_metadata()

# # Lock the calibrated gains so shots stay consistent
# calibrated_gains = meta["ColourGains"]
# picam2.set_controls({"AwbEnable": False, "ColourGains": calibrated_gains})
# print(f"Locked ColourGains at: {calibrated_gains}")

shot = 0
try:
    while True:
        cmd = input("Press [Enter] to fire (or 'q' + Enter to quit): ")
        if cmd.strip().lower() == "q":
            break

        for shot in range(100):
            time.sleep(0.002)

            # Grab frame + exact metadata together
            request = picam2.capture_request()
            meta = request.get_metadata()
            request.save_dng(IMG_DIR + f"shot_{shot:03d}.dng")
            request.save("main", IMG_DIR + f"shot_{shot:03d}.png")
            request.release()

            if verbose:
                print(
                    f"Saved shot_{shot:03d}.png | "
                    f"Actual Exposure: {meta.get('ExposureTime')} us | "
                    f"Gain: {meta.get('AnalogueGain'):.2f} | "
                    f"DigitalGain: {meta.get('DigitalGain', 0):.2f}"
                )
finally:
    picam2.stop()