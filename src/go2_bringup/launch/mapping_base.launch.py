#!/usr/bin/env python3
from __future__ import annotations

import os
import sys

from ament_index_python.packages import get_package_prefix, get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.actions import IncludeLaunchDescription
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.actions import ComposableNodeContainer, LoadComposableNodes
from launch_ros.descriptions import ComposableNode

sys.path.insert(0, os.path.dirname(__file__))

from _mapping_common import declare_launch_arguments, go2_description_paths


ARGUMENT_NAMES = [
    "use_sim_time",
    "person_follow_unitree_network_interface",
    "startup_motion_mode",
    "startup_motion_gait",
    "startup_motion_wait_s",
    "startup_motion_retries",
    "startup_motion_retry_interval_s",
    "zed_follow_params_path",
]


def generate_launch_description():
    launch_dir = os.path.dirname(__file__)
    use_sim_time = LaunchConfiguration("use_sim_time")

    # STARTUP MOTION 

    # person_follow_unitree_network_interface = LaunchConfiguration(
    #     "person_follow_unitree_network_interface"
    # )
    startup_motion_mode = LaunchConfiguration("startup_motion_mode")
    # startup_motion_gait = LaunchConfiguration("startup_motion_gait")
    # startup_motion_wait_s = LaunchConfiguration("startup_motion_wait_s")
    # startup_motion_retries = LaunchConfiguration("startup_motion_retries")
    # startup_motion_retry_interval_s = LaunchConfiguration("startup_motion_retry_interval_s")
    zed_follow_params_path = LaunchConfiguration("zed_follow_params_path")

    paths = go2_description_paths()
    # motion_mode_switcher_executable = os.path.join(
    #     get_package_prefix("go2_driver"),
    #     "lib",
    #     "go2_driver",
    #     "go2_motion_mode_switcher",
    # )

    robot_description = ParameterValue(
        Command(
            [
                "xacro ",
                paths["urdf_path"],
                # xacro selected in _mapping_common.py
                " camera_name:=zed",
                " camera_model:=zed2i",
                " use_zed_localization:=false",
            ]
        ),
        value_type=str,
    )

    robot_state_pub = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        parameters=[
            {
                "robot_description": robot_description,
                "use_sim_time": use_sim_time,
            }
        ],
    )
    state_pub = Node(
        package="go2_control",
        executable="go2_state",
        name="go2_state",
        output="screen",
    )
    odom_node = Node(
        package="go2_control",
        executable="odom_node",
        name="odom_node",
        output="screen",
    )
    base_tf = Node(
        package="go2_control",
        executable="base_to_base_tf",
        name="base_to_base_tf",
        output="screen",
    )
    go2_driver = Node(
        package="go2_driver",
        executable="go2_driver_node",
        name="go2_driver_node",
        output="screen",
    )
    imu_node = Node(
        package="wit_ros2_imu",
        executable="wit_ros2_imu",
        name="wit_ros2_imu",
        output="screen",
        remappings=[("/imu/data_raw", "/imu/data")],
    )
    lidar_pub = Node(
        package="go2_control",
        executable="go2_lidar",
        name="go2_lidar",
        output="screen",
    )

    # ZED & LiDAR

    zed_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory("zed_wrapper"), "launch", "zed_camera.launch.py")
        ),
        launch_arguments={
            "camera_name": "zed",
            "camera_model": "zed2i",
            "enable_ipc": "false",
            "use_intra_process_comms": "false",
            # grab_resolution / depth_stabilization / gray L+R images are set in
            # zed_follow_person.yaml -- zed_camera.launch.py doesn't take them as args.
            # TF ownership: go2 URDF puts zed_camera_link under base_link, so the ZED
            # must not publish odom->zed_camera_link or map->odom (VSLAM owns map->odom,
            # EKF owns odom->base_footprint). publish_urdf:=false stops the wrapper's own
            # robot_state_publisher; our URDF already includes the ZED links.
            # publish_imu_tf stays on: it's zed_left_camera_frame->zed_imu_link, which
            # VSLAM needs for imu_frame and isn't in the URDF.
            "publish_urdf": "false",
            "publish_tf": "false",
            "publish_map_tf": "false",
            "publish_imu_tf": "true",
            "ros_params_override_path": zed_follow_params_path,
        }.items(),
    )

    # Load VSLAM into the ZED wrapper's own container (created by zed_camera.launch.py
    # as /<camera_name>/zed_container) so the stereo images don't cross a process
    # boundary. LoadComposableNodes waits for the container's load service to appear.
    load_composable_nodes = LoadComposableNodes(
        target_container="/zed/zed_container",

        composable_node_descriptions=[
            ComposableNode(
                name="visual_slam_node",
                package="isaac_ros_visual_slam",
                plugin="nvidia::isaac_ros::visual_slam::VisualSlamNode",
                parameters=[{
                    "rectified_images": True,
                    # Isaac ROS VSLAM 4.x removed enable_imu_fusion; tracking_mode replaces it
                    # (0 = visual only [default], 1 = visual-inertial).
                    "tracking_mode": 1,
                    "imu_frame": "zed_imu_link",
                    # Robot body frame. VSLAM reads base_link -> camera optical frames from TF
                    # (URDF), so its poses come out for base_link, not the camera.
                    "base_frame": "base_link",
                    "map_frame": "map",
                    "odom_frame": "odom",
                    "image_jitter_threshold_ms": 100.0,
                    "camera_optical_frames": [
                        "zed_left_camera_frame_optical",
                        "zed_right_camera_frame_optical",
                    ],
                    "image_qos": "SENSOR_DATA",
                    # Must be on: without the SLAM backend, VSLAM's map pose equals its odom pose
                    # and the map->odom it publishes is always identity.
                    "enable_localization_n_mapping": True,
                    # VSLAM publishes map->odom; EKF keeps odom->base_footprint.
                    "publish_map_to_odom_tf": True,
                    "publish_odom_to_base_tf": False,
                }],
                remappings=[
                    ('visual_slam/image_0', '/zed/zed_node/left/gray/rect/image'),
                    ('visual_slam/camera_info_0', '/zed/zed_node/left/gray/rect/image/camera_info'),
                    ('visual_slam/image_1', '/zed/zed_node/right/gray/rect/image'),
                    ('visual_slam/camera_info_1', '/zed/zed_node/right/gray/rect/image/camera_info'),
                    ('visual_slam/imu', '/zed/zed_node/imu/data'),
                ], 
            ),
        ],
    )

    lidar_node = Node(
        name="sllidar_node",
        package="sllidar_ros2",
        executable="sllidar_node",
        output="screen",
        parameters=[
            {
                "channel_type": "serial",
                "serial_port": "/dev/ttyUSB0",
                "serial_baudrate": 256000,
                "frame_id": "laser",
                "inverted": False,
                # angle_compensate bins samples onto a FIXED uniform grid so every
                # /scan has the same length. slam_toolbox REQUIRES this: with
                # angle_compensate:False the over-speeding lidar (~12.6 Hz) emits a
                # VARIABLE number of raw samples per rev (795, 801, 788 ...), and
                # slam_toolbox rejected every one ("LaserRangeScan contains 795 range
                # readings, expected 1022") -> the map never built. True trades a small,
                # drifting angular gap (the over-speed leaves some grid cells empty, which
                # SLAM treats as no-return and ignores) for fixed-length scans SLAM accepts.
                # The 3D L1 lidar (go2_lidar -> /pointcloud) now covers obstacle gaps.
                # Ideal long-term fix: slow the lidar motor to its rated 10 Hz so the grid
                # is fully sampled with no empty cells.
                "angle_compensate": True,
                "scan_mode": "Sensitivity",
            }
        ],
        remappings=[("/laserscan", "/scan")],
    )
    ekf_node = Node(
        package="robot_localization",
        executable="ekf_node",
        name="ekf_filter_node",
        output="screen",
        # EKF config file stored in go2_bringup declared in go2_bringup->_mapping_common.py
        parameters=[paths["ekf_cfg"], {"use_sim_time": use_sim_time}],
        remappings=[("odometry/filtered", "odometry/filtered")],
    )
    startup_motion_switcher = ExecuteProcess(
        cmd=[
            # motion_mode_switcher_executable,
            "--network-interface",
            # person_follow_unitree_network_interface,
            # "--motion-mode",
            # startup_motion_mode,
            # "--gait",
            # startup_motion_gait,
            # "--wait",
            # startup_motion_wait_s,
            # "--retries",
            # startup_motion_retries,
            # "--retry-interval",
            # startup_motion_retry_interval_s,
        ],
        output="screen",
    )

    rviz2 = Node(
        package="rviz2",
        executable="rviz2",
        # map->odom comes from slam_toolbox in mapping_nav.launch.py (included by
        # mapping.launch.py). When running this file alone, pass rviz_fixed_frame:=odom.
        arguments=["-d", paths["rviz_cfg"], "-f", LaunchConfiguration("rviz_fixed_frame")],
    )

    return LaunchDescription(
        declare_launch_arguments(ARGUMENT_NAMES, launch_dir) +
        [
            DeclareLaunchArgument(
                "rviz_fixed_frame",
                default_value="map",
                description="RViz fixed frame; use odom when running mapping_base alone (no SLAM)",
            ),
            # Robot geometry (replaces robot.launch.py's robot_state_publisher +
            # go2_robot_sdk go2_driver_node). Uses unitree_go/LowState directly, so the
            # go2_ros_sdk_ws go2_interfaces package is not needed.
            robot_state_pub,   # URDF (go2_description xacro) -> /robot_description + /tf for links
            state_pub,         # /lowstate -> /joint_states (leg joints)
            base_tf,           # base_footprint -> base_link
            # go2_driver,
            imu_node,
            # startup_motion_switcher,  # executable path is commented out above -> crashes with FileNotFoundError
            odom_node,
            ekf_node,
            lidar_pub,
            zed_launch,
            load_composable_nodes,  # loads visual_slam_node into /zed/zed_container
            # lidar_node,
            rviz2
        ]
    )
