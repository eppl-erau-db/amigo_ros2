# AMIGO ROS2 Humble

AMIGO (Autonomous Machine for Inspecting Gas and Operations) is a ROS2 Humble-based robotic system developed by the Engineering Physics Propulsion Lab (EPPL) at Embry-Riddle Aeronautical University. Leveraging Unitree's Go2 quadruped robot, AMIGO provides autonomous navigation and inspection workflows for industrial environments.

## Requirements and Background

This repository contains the software stack for running AMIGO on ROS2 Humble. The current primary camera is a ZED X Mini, but the launch files and URDF can be adapted for Intel RealSense cameras if desired.

## Org Chart

![Org Chart](./OrgChartAMIGO.png)

### Navigation Architecture

- Indoor localization is done with an EKF to fuse cuVSLAM and SLAM Toolbox and publish a map->odom and map->base_footprint tf indoors. 
- Outdoor localization is done with cross-view localization.
- Navigation is doen with a frontier explorer algorithm on top of Nav2. These approaches allow plug and play implementation of specific explorers, planners, and controllers.

![System Architecture](./AMIGO_SysArch.jpg)

### Hardware (current reference build)

- Jetson AGX Orin or Thor (JetPack 6.1) or Ubuntu 24.04 x86_64
- Unitree Go2
- RPLiDAR
- ZED 2i (primary camera) or Intel RealSense D435i/D455 (alternate)
- Yahboom 10-axis IMU
- GPS receiver (u-blox ZED-F9R tested)
- Network access for package installation
- reSpeaker USB 4-Mic Array XVF3000 v2.0

### Workspace layout

- `src/go2_bringup`: launch files for mapping, navigation, GPS
- `src/go2_description`: URDF, RViz configs, navigation and localization configs
- `src/go2_control`: logging, navigation scripts, GPS helpers
- `src/zed-ros2-wrapper`: ZED ROS2 wrapper (requires ZED SDK)
- `qtquick_test/qtquick_test-main`: QtQuick monitoring UI

## Setup

### Install ROS2 Jazzy

Follow the official ROS2 Humble install guide for Ubuntu 24.04. For Jetson, ensure JetPack 6.1 is installed first.

### Clone the repository

```bash
mkdir -p ~/workspaces
cd ~/workspaces
git clone --recurse-submodules https://github.com/eppl-erau-db/amigo_ros2.git
cd amigo_ros2
git submodule update --init --recursive
```
### Set up Virtual Environment for Go2 SDK 
#### The SDK referenced at the bottom contains dependencies that you wouldn't want system-wide

```bash
```

### Install dependencies

```bash
sudo apt update
rosdep update
rosdep install --from-paths src --ignore-src -r -y
```

### Install IMU deps
```
mkdir WitImu_ws
cd WitImu_ws
mkdir src
```
In the ![repo](https://github.com/YahboomTechnology/10-axis_IMU_Module/blob/main/) Download the wit_ros2_imu zip file from the Google Drive and extract it into the src directory.

```
echo "source ~/WitImu_ws/install/setup.bash" >> ~/.bashrc
source ~/.bashrc
```
Bind serial port

```
cd ~/WitImu_ws/src/wit_ros_imu
sudo chmod 777 bind_usb.sh
sudo sh bind_usb.sh
```

<!-- ### Install ONNX Runtime
#### (This is necessary for audio_utils)

```bash
cd /tmp
wget https://github.com/microsoft/onnxruntime/releases/download/v1.15.1/onnxruntime-linux-aarch64-1.15.1.tgz
tar xf onnxruntime-linux-aarch64-1.15.1.tgz
cd onnxruntime-linux-aarch64-1.15.1

sudo cp lib/libonnxruntime.so.1.15.1 /usr/local/lib/
sudo ln -sf libonnxruntime.so.1.15.1 /usr/local/lib/libonnxruntime.so
sudo mkdir -p /usr/local/include/onnxruntime/core/session
sudo cp include/* /usr/local/include/onnxruntime/
sudo cp include/* /usr/local/include/onnxruntime/core/session/
sudo ldconfig
``` -->

### Setup Unitree Go2 SDK and ethernet connection using [this guide](https://support.unitree.com/home/en/developer/ROS2_service)

### Install Unitree Go2 SDK as a binary package

1. Download Source [here](https://github.com/unitreerobotics/unitree_sdk2)

2. Clone into home directory and rename to ~/unitree_sdk2-main

##### There are steps to install the sdk in /opt. Follow the steps on their docs

3. Steps on the Unitree SDK Repo
```bash
sudo apt-get update
sudo apt-get install -y cmake g++ build-essential libyaml-cpp-dev libeigen3-dev libboost-all-dev libfmt-dev

cd ~/unitree_sdk2-main/
mkdir build
cd build
cmake ..
sudo make install
```

#### 3. Install Deps

```bash
sudo apt-get update
sudo apt-get install -y cmake g++ build-essential libyaml-cpp-dev libeigen3-dev libboost-all-dev libfmt-dev
```

#### 4. Build as a Binary Package

```bash
cd ~/unitree_sdk2-main/
mkdir build
cd build
cmake ..
sudo make install
```

### Install Go2 SDK [here](https://github.com/abizovnuralem/go2_ros2_sdk)

1. Create a new workspace and virtual environment of the same name (I did go2_ros_sdk)

2. Add URI

```bash
sudo nmcli con add type ethernet ifname <your ethernet interface> con-name go2 ipv4.method manual ipv4.addresses 192.168.123.99/<port number>
sudo nmcli con up go2
```

To obtain network interface and port number, do this

```bash
ifconfig
ip -br addr show end0
```

Delete URI if needed

```bash
sudo nmcli con delete <URI>
```

3. Set environment variables

```bash
export CONN_TYPE=cyclonedds ROBOT_IP=192.168.123.161 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp

export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="enP2p1s0" priority="default" multicast="default"/></Interfaces></General></Domain></CycloneDDS>'
```
4. Verify the CycloneDDS URI

```bash
nmcli -t -f NAME,UUID con show | grep go2
ip -br addr show enP2p1s0; nmcli -t -f NAME,DEVICE,STATE con show | grep -i -E "go2|enP2p1s0"; ping -c 3 -W 1 -I enP2p1s0 192.168.123.161 2>&1 | tail -3
```

### ZED SDK (if using ZED)

Install the Stereolabs ZED SDK before building so `zed-ros2-wrapper` can compile. Follow the Stereolabs installation guide for your platform.

### Build the workspace 
#### If using ZED SDK 

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install
```

#### If not using ZED SDK
```bash
colcon build --symlink-install --colcon-ignore-regex ".*zed_" 
```

### Source the environment

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
```

## Camera selection

### ZED (default)

The default URDF and mapping launch files assume a ZED camera and include the ZED macro in `src/go2_description/urdf/go2.urdf.xacro`. Ensure the ZED SDK is installed and the `zed-ros2-wrapper` package builds successfully.

### RealSense (alternative)

To use RealSense cameras:

1. Install the Intel RealSense ROS2 wrapper (`realsense-ros`).
2. Update `src/go2_description/urdf/go2.urdf.xacro` to replace the ZED macro with the RealSense URDF macro.
3. Update the launch files in `src/go2_bringup/launch` to start the RealSense driver and remap any camera topics as needed.

## Mapping and pose logging

### Mapping

```bash
ros2 launch go2_bringup mapping.launch.py
```

### Pose logging

- Log a normal navigation pose:

```bash
ros2 action send_goal /log_pose go2_interfaces/action/LogPose "{task_type: 'normal'}"
```

- Log a task pose:

```bash
ros2 action send_goal /log_pose go2_interfaces/action/LogPose "{task_type: 'task'}"
```

### Save the map

```bash
ros2 run nav2_map_server map_saver_cli -f src/go2_description/maps/<MAP_NAME> --free 0.25 --occ 0.65 --fmt png
```

## Localization and navigation

1. Update the map in `src/go2_description/config/slam_toolbox_localization.yaml`:
   - `map_file_name`
   - `map_start_pose`
2. Launch localization and navigation:

```bash
ros2 launch go2_bringup go2_deploy.launch.py rviz:=true initial_pose:=false
```

3. Start the navigation script:

```bash
ros2 run go2_control task_nav_to_pose_test
```

## GPS navigation (optional)

```bash
ros2 launch go2_bringup gps.launch.py use_rviz:=true use_mapviz:=true
```

## QtQuick monitoring UI

```bash
pip3 install PySide6
sudo apt install libxcb-cursor0
python3 qtquick_test/qtquick_test-main/main.py
```

## References and Citations

### Nav2

**S. Macenski, F. Martin, R. White, J. Clavero. The Marathon 2: A Navigation System. IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS), 2020.**

- @InProceedings{macenski2020marathon2,
  title = {The Marathon 2: A Navigation System},
  author = {Macenski, Steve and Martin, Francisco and White, Ruffin and Gines Clavero, Jonatan},
  year = {2020},
  booktitle = {2020 IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)},
  url = {https://github.com/ros-planning/navigation2},
  pdf = {https://arxiv.org/abs/2003.00368}
  }

**S. Macenski, T. Moore, DV Lu, A. Merzlyakov, M. Ferguson, From the desks of ROS maintainers: A survey of modern and capable mobile robotics algorithms in the robot operating system 2, Robotics and Autonomous Systems, 2023.**

  - @article{macenski2023survey,
    title={From the desks of ROS maintainers: A survey of modern and capable mobile robotics algorithms in the robot operating system 2},
    author={S. Macenski, T. Moore, DV Lu, A. Merzlyakov, M. Ferguson},
    year={2023},
    journal = {Robotics and Autonomous Systems}
    }

**S. Macenski, M. Booker, J. Wallace, Open-Source, Cost-Aware Kinematically Feasible Planning for Mobile and Surface Robotics. 2024.**

- @article{macenski2024smac,
  title={Open-Source, Cost-Aware Kinematically Feasible Planning for Mobile and Surface Robotics},
  author={Steve Macenski and Matthew Booker and Josh Wallace},
  year={2024},
  journal = {Arxiv}
  }

## Contributors

We are a team of researchers from the [Engineering Physics Propulsion Lab (EPPL)](https://daytonabeach.erau.edu/about/labs/engineering-physics-propulsion-lab) at Embry-Riddle Aeronautical University. You can find more about our work and connect with us on [LinkedIn](https://www.linkedin.com/company/eppl-erau-db/posts/?feedView=all).

## Thanks

Special thanks to:

- @brimokz, his repository helped us understand how to integrate the Go2 software.
  Check out his repository: https://github.com/abizovnuralem/go2_ros2_sdk

- Check out The RoboVerse Discord channel where you will find everything Go2 related.
