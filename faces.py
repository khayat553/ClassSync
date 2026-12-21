"""YuNet detection + SFace embeddings; only accepts one face per image."""
import base64, json, threading
from pathlib import Path
import cv2, numpy as np
ROOT=Path(__file__).parent/'models'
LOCK=threading.Lock()
def ready(): return all((ROOT/f).is_file() for f in ['yunet.onnx','sface.onnx'])
def embedding(data):
    if not ready(): raise ValueError('Face models unavailable. Run python scripts/download_models.py.')
    try:
        raw=base64.b64decode(data.split(',')[-1],validate=True)
        if len(raw)>2_000_000: raise ValueError()
        image=cv2.imdecode(np.frombuffer(raw,dtype=np.uint8),cv2.IMREAD_COLOR)
        if image is None or max(image.shape[:2])>4096: raise ValueError()
    except Exception as exc: raise ValueError('Provide a valid JPEG/PNG camera frame smaller than 2 MB and 4096 pixels.') from exc
    h,w=image.shape[:2]
    with LOCK:
        detector=cv2.FaceDetectorYN.create(str(ROOT/'yunet.onnx'),'',(w,h),0.9,0.3,5000)
        recognizer=cv2.FaceRecognizerSF.create(str(ROOT/'sface.onnx'),'')
        _,faces=detector.detect(image)
        if faces is None or len(faces)!=1: raise ValueError('Exactly one clearly visible face is required.')
        if min(faces[0][2:4])<80: raise ValueError('Move closer: the face is too small.')
        vector=recognizer.feature(recognizer.alignCrop(image,faces[0])).flatten()
    norm=np.linalg.norm(vector)
    if not np.isfinite(norm) or norm==0: raise ValueError('Face embedding failed. Retake the photo.')
    return (vector/norm).tolist()
def similarity(a,b):
    """Best sample score for one student; also accepts legacy single vectors."""
    probe=np.asarray(a,dtype=float)
    samples=np.asarray(b,dtype=float)
    if samples.ndim==1: samples=samples.reshape(1,-1)
    if probe.ndim!=1 or not probe.size or samples.ndim!=2 or samples.shape[1]!=probe.size or not 1<=len(samples)<=10:
        raise ValueError('Invalid face template dimensions.')
    if not np.isfinite(probe).all() or not np.isfinite(samples).all():
        raise ValueError('Invalid face template values.')
    probe=probe/np.linalg.norm(probe) if np.linalg.norm(probe) else probe
    norms=np.linalg.norm(samples,axis=1,keepdims=True); norms[norms==0]=1
    return float(np.max((samples/norms) @ probe))

def class_embeddings(data):
    """Detect multiple faces; return boxes and embeddings for sufficiently large faces."""
    if not ready(): raise ValueError('Face models unavailable.')
    try:
        raw=base64.b64decode(data.split(',')[-1],validate=True)
        if len(raw)>12_000_000: raise ValueError()
        image=cv2.imdecode(np.frombuffer(raw,dtype=np.uint8),cv2.IMREAD_COLOR)
        if image is None or max(image.shape[:2])>6000 or image.shape[0]*image.shape[1]>24_000_000: raise ValueError()
    except Exception as exc: raise ValueError('Use a JPEG/PNG under 12 MB, 6000 pixels per side and 24 megapixels.') from exc
    h,w=image.shape[:2]; scale=min(1.,2560/max(h,w))
    small=cv2.resize(image,(round(w*scale),round(h*scale))) if scale<1 else image
    results=[]
    with LOCK:
        detector=cv2.FaceDetectorYN.create(str(ROOT/'yunet.onnx'),'',(small.shape[1],small.shape[0]),0.6,0.3,5000)
        recognizer=cv2.FaceRecognizerSF.create(str(ROOT/'sface.onnx'),'')
        _,detected=detector.detect(small)
        if detected is None: raise ValueError('No faces detected. Take a clearer, closer photo.')
        if len(detected)>100: raise ValueError('Use separate photos for groups of at most 100 visible faces.')
        for face in detected:
            face=face.copy();face[:14]/=scale
            row={'box':[round(float(x)) for x in face[:4]]}
            if min(face[2:4])<40:
                row['reason']='Face too small; take a closer photo.'
            else:
                vector=recognizer.feature(recognizer.alignCrop(image,face)).flatten()
                norm=np.linalg.norm(vector)
                if not np.isfinite(norm) or norm==0:
                    row['reason']='Face embedding failed; retake the photo.'
                else:
                    row['embedding']=(vector/norm).tolist()
            results.append(row)
    return {'width':w,'height':h,'faces':results}
