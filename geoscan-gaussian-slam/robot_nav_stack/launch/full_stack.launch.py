"""
机器人全栈启动文件：FAST-LIVO2 定位 + 3DGS 建图 + Nav2 导航规划
平台：宇树 Go2 + Livox Mid360 + RGB 相机 + IMU
ROS2 Humble

用法:
  ros2 launch robot_nav_stack full_stack.launch.py use_sim:=false
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    use_sim = LaunchConfiguration("use_sim")
    pkg = FindPackageShare("robot_nav_stack")

    config_dir = PathJoinSubstitution([pkg, "config"])
    fastlio_params = PathJoinSubstitution([config_dir, "fastlio2_odom.yaml"])
    nav2_params = PathJoinSubstitution([config_dir, "nav2_params.yaml"])

    declare_use_sim = DeclareLaunchArgument(
        "use_sim", default_value="false",
        description="true=Gazebo仿真, false=实机Go2")

    # 定位：FAST-LIVO2（需单独安装 HKU-MARS/FAST-LIVO2）
    fastlio_node = Node(
        package="fast_livo",
        executable="fastlivo_mapping",
        name="fastlivo_mapping",
        parameters=[fastlio_params],
        remappings=[("/Odometry", "/odom")],
        output="screen",
        condition=None,  # 实机与仿真共用
    )

    # 3DGS 场景桥接：把高斯点云发布为可视化/占据栅格源
    gaussian_bridge = Node(
        package="robot_nav_stack",
        executable="gaussian_to_costmap.py",
        name="gaussian_to_costmap",
        parameters=[{"resolution": 0.1}],
        output="screen",
    )

    # Nav2 导航栈（定位来自 /odom，不用 amcl）
    nav2_bringup = IncludeLaunchDescription(
        os.path.join(get_package_share_directory("nav2_bringup"), "launch", "navigation_launch.py"),
        launch_arguments={
            "params_file": nav2_params,
            "use_sim_time": use_sim,
        }.items(),
    )

    # 可视化
    rviz = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        arguments=["-d", PathJoinSubstitution([pkg, "rviz", "nav_view.rviz"])],
        output="screen",
    )

    return LaunchDescription([
        declare_use_sim,
        LogInfo(msg=["[GS-SLAM Stack] use_sim=", use_sim]),
        fastlio_node,
        gaussian_bridge,
        nav2_bringup,
        rviz,
    ])
