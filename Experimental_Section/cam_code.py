import time
from gpiozero import OutputDevice
from picamera2 import Picamera2

laser_ttl = OutputDevice(17, initial_value=False)
IMG_DIR = "img/"

picam2 = Picamera2()

# Lock controls inside the config so frame 0 uses them
config = picam2.create_still_configuration(
    main={"format": "RGB888"},
    controls={
        "AeEnable": False,
        "AwbEnable": False,
        "ExposureTime": 30,
        "AnalogueGain": 10.0,
        "ColourGains": (1.0, 1.0),
        "Contrast": 1.0,
    }
)
picam2.configure(config)
picam2.start()

# Flush initial pipeline buffers
for _ in range(5):
    picam2.capture_metadata()

shot = 0
try:
    while True:
        cmd = input("Press [Enter] to fire (or 'q' + Enter to quit): ")
        if cmd.strip().lower() == "q":
            break

        shot += 1
        laser_ttl.on()
        time.sleep(0.002)

        # Grab frame + exact metadata together
        request = picam2.capture_request()
        meta = request.get_metadata()
        request.save("main", IMG_DIR + f"shot_{shot:03d}.png")
        request.release()

        laser_ttl.off()
        print(
            f"Saved shot_{shot:03d}.png | "
            f"Actual Exposure: {meta.get('ExposureTime')} us | "
            f"Gain: {meta.get('AnalogueGain'):.2f} | "
            f"DigitalGain: {meta.get('DigitalGain', 0):.2f}"
        )
finally:
    laser_ttl.off()
    picam2.stop()