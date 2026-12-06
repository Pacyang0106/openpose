"""Verify the installed official BODY_25 weights and run a real image inference."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'vendor/openpose/build/python'))
# Avoid excessive BLAS threads competing with OpenPose's own workers.
os.environ.setdefault('OPENBLAS_NUM_THREADS', '4')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('--resolution', default='-1x256')
    args = parser.parse_args()
    model = ROOT / 'models/pose/body_25/pose_iter_584000.caffemodel'
    md5 = hashlib.md5(model.read_bytes()).hexdigest()
    if md5 != '78287b57cf85fa89c03f1393d368e5b7':
        raise SystemExit('BODY_25 權重雜湊不符。')
    import cv2
    from openpose import pyopenpose as op
    image = cv2.imread(str(args.image))
    if image is None:
        raise SystemExit('無法讀取測試圖片。')
    scale = min(1, 1000 / max(image.shape[:2]))
    image = cv2.resize(image, None, fx=scale, fy=scale)
    wrapper = op.WrapperPython()
    wrapper.configure({'model_folder': str(ROOT / 'models') + '/', 'model_pose': 'BODY_25',
                       'net_resolution': args.resolution, 'render_pose': 1, 'number_people_max': 5})
    wrapper.start()
    try:
        timings = []
        for _ in range(2):
            datum = op.Datum()
            datum.cvInputData = image
            started = time.perf_counter()
            wrapper.emplaceAndPop(op.VectorDatum([datum]))
            timings.append(time.perf_counter() - started)
        people = datum.poseKeypoints.tolist() if datum.poseKeypoints is not None else []
        if not people:
            raise SystemExit('模型已載入，但此照片未偵測到人物。')
        if any(len(person) != 25 for person in people):
            raise SystemExit('關節點數量不符。')
        output = ROOT / 'verification'
        output.mkdir(exist_ok=True)
        cv2.imwrite(str(output / 'body25-preview.jpg'), datum.cvOutputData)
        result = {'model_md5': md5, 'model': 'BODY_25', 'backend': 'CMU OpenPose CPU_ONLY',
                  'image': str(args.image.resolve()), 'resolution': args.resolution,
                  'people': len(people), 'keypoints_per_person': 25,
                  'inference_seconds': timings, 'pose_keypoints': people}
        (output / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
        print(json.dumps({k: v for k, v in result.items() if k != 'pose_keypoints'}, ensure_ascii=False), flush=True)
    finally:
        wrapper.stop()


if __name__ == '__main__':
    main()
