#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import Float32MultiArray
from cv_bridge import CvBridge
import numpy as np
from ultralytics import YOLO

# COCO keypoint names for reference (17 points)
COCO_KP_NAMES = [
    "nose","left_eye","right_eye","left_ear","right_ear",
    "left_shoulder","right_shoulder","left_elbow","right_elbow",
    "left_wrist","right_wrist","left_hip","right_hip",
    "left_knee","right_knee","left_ankle","right_ankle"
]

class YoloPoseNode(Node):
    def __init__(self):
        super().__init__('yolo_pose_node')
        # Declare parameter for model path
        self.declare_parameter('model', 'yolov8n-pose.pt')
        model_name = self.get_parameter('model').value
        self.get_logger().info(f'Loading YOLOv8 Pose model: {model_name}')

        # Load YOLO model
        self.model = YOLO(model_name)

        # Bridge to convert ROS Image -> OpenCV
        self.bridge = CvBridge()

        # Subscribe to camera topic
        self.sub = self.create_subscription(
            Image, '/camera/image_raw', self.cb_image, 10)

        # Publisher for keypoints
        self.pub = self.create_publisher(Float32MultiArray, '/human_pose', 10)

    def cb_image(self, msg: Image):
        try:
            cv_img = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except Exception as e:
            self.get_logger().error(f'cv_bridge error: {e}')
            return

        # Run YOLOv8 pose detection
        results = self.model(cv_img, imgsz=640)

        if not results or results[0].keypoints is None:
            arr = Float32MultiArray()
            arr.data = []
            self.pub.publish(arr)
            return

        kps_data = results[0].keypoints.data  # shape: (N, 17, 3)
        if kps_data is None or kps_data.size == 0:
            arr = Float32MultiArray()
            arr.data = []
            self.pub.publish(arr)
            return

        # Take first detected person
        first = kps_data[0]  # (17, 3)
        flattened = []
        for pt in first:
            x, y, conf = float(pt[0]), float(pt[1]), float(pt[2])
            flattened.extend([x, y, conf])

        msg_out = Float32MultiArray()
        msg_out.data = flattened
        self.pub.publish(msg_out)

def main(args=None):
    rclpy.init(args=args)
    node = YoloPoseNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
