# Keystone for CasaOS

This setup runs [Keystone](https://github.com/seeARMS/keystone) on CasaOS. Keystone is a virtual UniFi **AI Key** and **AI Port**. UniFi Protect adopts it and uses it for AI analysis.

Keystone is a third-party project. Ubiquiti does not support it. A Protect update can break it.

## Before you start

- UniFi console with Protect 7.3 or later. Keystone does not replace the console.
- CasaOS host on the same LAN as the console, with a fixed IP address.
- RAM: 8 GB minimum with all features on (Pi 5 file: 4 GB). 16 GB is better if descriptions run on the CPU.

## Select a file

| Host | File | Event descriptions |
| --- | --- | --- |
| x86 without an Intel or NVIDIA GPU | `docker-compose.yml` | Built in, on the CPU |
| Intel iGPU or Arc | `docker-compose.intel.yml` | Built in, on the GPU |
| NVIDIA GPU (GTX 16 / RTX 20 or newer) | `docker-compose.nvidia.yml` | Ollama container, included |
| Raspberry Pi 5, other ARM64 | `docker-compose.pi5.yml` | Off |

If you are not sure and the host is x86, use `docker-compose.yml`.

The Pi 5 file is tuned for faces, persons and license plates. The other files turn on: search, search of older events, event descriptions, faces, Enhance Face, license plates, speech transcripts and third-party cameras. To turn off a feature, set its value to `false`. For descriptions, set `KEYSTONE_VISION_PROVIDER` to `disabled`.

### NVIDIA

- The Ollama model needs a GPU with 6 GB VRAM or more. The first start downloads it.
- If Ollama already runs on the host, remove the `ollama` service and use your Ollama. Port 11434 can have only one server.

### Raspberry Pi 5

This file is tuned for face recognition, person detection and license plates. Enhance Face is on. Search is also on, because G4/G5 face recognition uses the same job. The other features are off.

- Use a 64-bit OS. `uname -m` must show `aarch64`. The default 16K-page kernel is OK.
- RAM: 4 GB minimum, 8 GB recommended.
- Use an SSD, not an SD card. The search database writes frequently.
- Use a cooler and wired Ethernet.
- All AI runs on the CPU. Keystone does not support the Raspberry Pi AI HAT+ or Google Coral.

Camera types:

- **G4/G5:** the camera detects persons. The Pi only finds faces and plates. If all cameras are G4 or newer, set `KEYSTONE_AIPORT_ENABLED` to `false`.
- **G6:** the camera recognizes faces itself.
- **Third-party:** the Pi detects persons and faces. Start with one or two cameras, then add more.

If the dashboard shows that a camera is behind live video, make these changes in this sequence:

1. Set `KEYSTONE_AIPORT_DETECT_FPS` to `1`.
2. Set `KEYSTONE_AIPORT_DETECTOR_VARIANT` to `yolox_tiny`.

For good face results:

- Mount the camera near head height, at a door or path. Point it at the front of the face.
- A face must be 40 pixels wide or more in the picture. Keystone ignores smaller, blurred or side faces.
- In Protect, turn on only **Person**, **Vehicle**, **Face** and **License Plate** detections for third-party cameras.
- Give names to people in **Protect > Faces**.

## Install

1. Make sure that host ports 443, 5432, 8080, 8088 and UDP 10001 are free:

   ```bash
   sudo ss -lntup | grep -E ':(443|5432|8080|8088|10001) '
   ```

   No output means that the ports are free. If a port is in use, see [Port conflict](#port-conflict).
2. In CasaOS, open **App Store > Custom Install > Import**. Paste the file.
3. Set `KEYSTONE_CONTROLLER_HOST` to the IP address of the console.
4. Install. The first start downloads the AI models.
5. Open the dashboard: `http://CASAOS-IP:8088`.

## Set up Protect

1. Open **UniFi Devices**. Adopt the **AI Key**, then the **AI Port**. If Protect asks for a login, use `ubnt` / `ubnt`.
2. Open **Settings > Intelligence**. Set **Basic Understanding** to off, then on. Select **Apply Changes**.
3. Turn on **Smart Detections** for each camera.
4. G4/G5 cameras: under **Legacy Camera Enhancement**, turn on **Face Recognition** and **License Plate Recognition**.
5. Third-party cameras: pair each ONVIF camera with the AI Port. Then turn on its smart detections, **Face** and **License Plate**.

6. For speech transcripts, turn on **Speech** audio detection on cameras with a microphone.

Test: wait for a new event, then search for it in Protect (example: "red car").

## Port conflict

Protect uses fixed ports. If another app uses one, give Keystone its own IP address. This needs wired Ethernet.

1. Find the network interface name (example: `eth0`):

   ```bash
   ip route show default
   ```

2. In the compose file, replace `network_mode: host` with:

   ```yaml
       networks:
         lan:
           ipv4_address: 192.168.1.50   # a free IP address, outside the DHCP range
   ```

3. Add this at the end of the file:

   ```yaml
   networks:
     lan:
       driver: macvlan
       driver_opts:
         parent: eth0
       ipam:
         config:
           - subnet: 192.168.1.0/24
             gateway: 192.168.1.1
   ```

4. Open the dashboard at the new IP address. The CasaOS host itself cannot reach this address. Use a different device. The CasaOS app icon opens the wrong address.

## Problems

| Problem | Correction |
| --- | --- |
| Container restarts again and again | Read the container log. Usual causes: incorrect console IP address, or a port in use. |
| Keystone is not in UniFi Devices | Put the host on the same VLAN as the console, or read [Adopting across VLANs](https://keystone.armstr.ng/docs/networking/ports-and-vlans/#adopting-across-vlans). |
| Log shows `unauthorized peer <IP>` | Add `KEYSTONE_CONTROLLER_TRUSTED_PEERS: "<IP>"` to `environment`, if that IP address is your console. |
| Not enough RAM | Set `KEYSTONE_EMBEDDINGS_QUANTIZATION` to `int8`. Then turn off features that you do not use. |

## Privacy and license

- The dashboard has no login. All devices on the LAN can see recent events. To close it, set `KEYSTONE_WEB_BIND_HOST` to `127.0.0.1`.
- The default face models are licensed for non-commercial research only. Local laws can apply to face recognition. To turn it off, set `KEYSTONE_FACES_ENABLED` to `false`.
- Speech transcripts record what people say. Make sure that local law permits this.
- Do not open these ports to the internet.
