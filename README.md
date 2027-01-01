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
| Proxmox VM with a Quadro M1200: GPU for persons, faces, plates | `docker-compose.proxmox-m1200-gpu.yml` | Off |
| Proxmox VM with a Quadro M1200: Keystone and Wyze Protect Bridge together | `docker-compose.proxmox-m1200-wyze.yml` | Off |
| Proxmox VM with a Quadro M1200: GPU for event descriptions | `docker-compose.proxmox-m1200.yml` | Ollama container, on the GPU |
| Raspberry Pi 5, other ARM64 | `docker-compose.pi5.yml` | Off |

If you are not sure and the host is x86, use `docker-compose.yml`.

The Pi 5 file is tuned for faces, persons and license plates. The Proxmox file is described below. The other files turn on: search, search of older events, event descriptions, faces, Enhance Face, license plates, speech transcripts and third-party cameras. To turn off a feature, set its value to `false`. For descriptions, set `KEYSTONE_VISION_PROVIDER` to `disabled`.

### NVIDIA

- The Ollama model needs a GPU with 6 GB VRAM or more. The first start downloads it.
- If Ollama already runs on the host, remove the `ollama` service and use your Ollama. Port 11434 can have only one server.

### Proxmox VM with a Quadro M1200

Keystone's standard images cannot use this GPU, because it is too old (Maxwell). There are two files. Use one of them:

- `docker-compose.proxmox-m1200-gpu.yml`: a modified Keystone. The GPU finds persons, faces and plates. Event descriptions are off.
- `docker-compose.proxmox-m1200.yml`: the standard Keystone on the CPU. The GPU writes event descriptions with Ollama.

How the modified Keystone works: the `maxwell` folder adds a small worker process with ONNX Runtime 1.14.1, the last version that has code for this GPU. Keystone sends the pictures to it. If the GPU fails, Keystone uses the CPU and tries the GPU again after 5 minutes. The image is built from Keystone 0.1.15 and does not update itself. To update, change the version in `maxwell/Dockerfile`. The build stops if the new version does not fit.

Get access to the image: GitHub makes it private. Do one of these:

- In GitHub, open your profile > **Packages** > **keystone-maxwell** > **Package settings** > **Change visibility** > **Public**.
- Or sign in on the VM with a GitHub token that has `read:packages`:

  ```bash
  sudo docker login ghcr.io -u daviied
  ```

VM settings in Proxmox:

- **Processor > Type:** `host`. Other types can hide CPU functions (AVX2) that make the AI models fast. Use 4 cores or more.
- **Memory:** 8 GB or more.
- **Network:** a bridge on the same LAN as the console (usually `vmbr0`), with a fixed IP address for the VM.
- **Secure Boot:** off, or the NVIDIA driver possibly does not load.

In the VM:

1. Make sure that the VM sees the GPU:

   ```bash
   lspci | grep -i nvidia
   ```

2. Install the NVIDIA driver, branch **580**. Use the proprietary version, not the `-open` version. Branch 590 and later do not support this GPU. On Ubuntu:

   ```bash
   sudo apt update && sudo apt install -y nvidia-driver-580
   ```

   On Debian, use [NVIDIA's instructions](https://docs.nvidia.com/datacenter/tesla/driver-installation-guide/) and select branch 580.
3. Restart the VM. Then make sure that the driver works:

   ```bash
   nvidia-smi
   ```

4. Install the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html). Then connect it to Docker:

   ```bash
   sudo nvidia-ctk runtime configure --runtime=docker
   ```

   ```bash
   sudo systemctl restart docker
   ```

5. Test the GPU in Docker:

   ```bash
   docker run --rm --gpus all ubuntu nvidia-smi
   ```

6. Install one of the two files in CasaOS.
7. For the `-gpu` file, wait for the model downloads, then test the GPU. Each line must start with `OK`:

   ```bash
   docker exec keystone gpu-test
   ```

   For the Ollama file, wait for the first event, then see if the model is on the GPU. The **PROCESSOR** column must show `GPU`:

   ```bash
   docker exec keystone-ollama ollama ps
   ```

With the Ollama file, if the GPU does not work, set `KEYSTONE_VISION_PROVIDER` to `disabled` and remove the `ollama` service. All other features continue to work.

### Keystone and Wyze Protect Bridge together

`docker-compose.proxmox-m1200-wyze.yml` runs Keystone and [Wyze Protect Bridge](https://github.com/daviied/wyze-protect-bridge) on one VM. Keystone uses the GPU for AI. The bridge uses it for AI and video.

Keystone has its own IP address here. With `network_mode: host`, it cannot connect to the bridge cameras on the same computer.

1. Do the NVIDIA steps above.
2. In Proxmox, open the VM > **Hardware** > **Network Device**, and turn off **Firewall**. Its MAC filter can block the added addresses.
3. Uninstall the two separate apps in CasaOS. Keep their data. Their network and container names conflict with this file.
4. Change the lines marked `CHANGE`. Use two free addresses outside the DHCP range.
5. Install the file. The bridge is at `http://SERVER:8480`. The Keystone dashboard is at `http://KEYSTONE-ADDRESS:8088`. The VM itself cannot open the Keystone address.
6. In the bridge, use ONVIF for the cameras that you pair with the AI Port, and turn off AI there. If not, both apps look for persons.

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
| Log shows `close_code=1006` and `close_code=4403` again and again | Protect does not accept the saved adoption. See [Adopt again](#adopt-again). |
| Not enough RAM | Set `KEYSTONE_EMBEDDINGS_QUANTIZATION` to `int8`. Then turn off features that you do not use. |

### Adopt again

This removes only the identity of Keystone. Models, faces and history stay.

1. In Protect > **UniFi Devices**, remove the old AI Key and AI Port, if they are in the list.
2. Run these commands. For a different compose file, change the image name to the one in that file.

   ```bash
   sudo docker stop keystone
   sudo docker run --rm -v /DATA/AppData/keystone:/data --entrypoint keystone ghcr.io/daviied/keystone-maxwell:latest reset-adoption -c /data/config.yaml --state-dir /data/state --yes
   sudo docker start keystone
   ```

3. In Protect, adopt the new AI Key and AI Port. Then pair the cameras with the AI Port again.

## Privacy and license

- The dashboard has no login. All devices on the LAN can see recent events. To close it, set `KEYSTONE_WEB_BIND_HOST` to `127.0.0.1`.
- The default face models are licensed for non-commercial research only. Local laws can apply to face recognition. To turn it off, set `KEYSTONE_FACES_ENABLED` to `false`.
- Speech transcripts record what people say. Make sure that local law permits this.
- Do not open these ports to the internet.
