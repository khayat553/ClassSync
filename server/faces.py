"""YuNet detection + SFace embeddings, with pose/lighting-tolerant retries.

Detection retries (CLAHE contrast, horizontal flip, extra scale) only add
candidate faces; recognition thresholds are unchanged, so a side/downward
pose can be *found* more often without lowering the auto-mark bar.
"""
import base64, threading
from pathlib import Path
import cv2, numpy as np
ROOT=Path(__file__).resolve().parent.parent/'models'
LOCK=threading.Lock()
MAX_SAMPLES=10
def ready(): return all((ROOT/f).is_file() for f in ['yunet.onnx','sface.onnx'])

# ---- pure helpers (unit-tested) ----
def iou(a,b):
    """Intersection-over-union of two [x,y,w,h] boxes."""
    ax,ay,aw,ah=[float(v) for v in a[:4]]; bx,by,bw,bh=[float(v) for v in b[:4]]
    x1,y1=max(ax,bx),max(ay,by); x2,y2=min(ax+aw,bx+bw),min(ay+ah,by+bh)
    inter=max(0.,x2-x1)*max(0.,y2-y1); union=aw*ah+bw*bh-inter
    return inter/union if union>0 else 0.
def merge_detections(groups,iou_threshold=0.45):
    """Merge detection rows from several variants/scales, deduping overlaps.

    Each row is a YuNet row (box, 5 landmarks, score at index 14) already in
    original-image coordinates. Highest score wins an overlap cluster.
    """
    rows=[np.asarray(r,dtype=float) for g in groups for r in (g if g is not None else [])]
    rows.sort(key=lambda r: r[14] if len(r)>14 else 0.,reverse=True)
    kept=[]
    for row in rows:
        if all(iou(row[:4],k[:4])<iou_threshold for k in kept): kept.append(row)
    return kept
def unflip_detection(row,width):
    """Map a detection made on a horizontally flipped image back to original coords."""
    r=np.asarray(row,dtype=float).copy()
    r[0]=width-r[0]-r[2]
    for i in range(4,14,2): r[i]=width-r[i]
    # Landmark order mirrors too: swap eye pair and mouth-corner pair so
    # alignCrop sees right-eye/left-eye in the order it expects.
    r[4:6],r[6:8]=r[6:8].copy(),r[4:6].copy()
    r[10:12],r[12:14]=r[12:14].copy(),r[10:12].copy()
    return r
def augment_samples(existing,new,cap=MAX_SAMPLES):
    """Append new sample vectors, skipping duplicates, respecting the cap.

    Originals are never dropped to make room for augmented copies: when the
    cap is reached, later (augmented) vectors are the ones left out.
    """
    out=[list(v) for v in existing]
    for vec in new:
        vec=list(vec)
        if vec in out: continue
        if len(out)>=cap: break
        out.append(vec)
    return out[:cap]

def _decode(data,max_bytes,max_side):
    raw=base64.b64decode(data.split(',')[-1],validate=True)
    if len(raw)>max_bytes: raise ValueError()
    image=cv2.imdecode(np.frombuffer(raw,dtype=np.uint8),cv2.IMREAD_COLOR)
    if image is None or max(image.shape[:2])>max_side: raise ValueError()
    return image
def _clahe(image):
    lab=cv2.cvtColor(image,cv2.COLOR_BGR2LAB)
    l,a,b=cv2.split(lab)
    l=cv2.createCLAHE(clipLimit=2.0,tileGridSize=(8,8)).apply(l)
    return cv2.cvtColor(cv2.merge((l,a,b)),cv2.COLOR_LAB2BGR)
def _detect(image,threshold):
    h,w=image.shape[:2]
    detector=cv2.FaceDetectorYN.create(str(ROOT/'yunet.onnx'),'',(w,h),threshold,0.3,5000)
    _,faces=detector.detect(image)
    return [] if faces is None else [f for f in faces]
def _embed(recognizer,image,face):
    vector=recognizer.feature(recognizer.alignCrop(image,face)).flatten()
    norm=np.linalg.norm(vector)
    if not np.isfinite(norm) or norm==0: raise ValueError('Face embedding failed. Retake the photo.')
    return (vector/norm).tolist()

def embedding(data):
    """One face -> embedding. Retries CLAHE/flip only if the plain pass fails,
    so frontal behaviour is identical to before; side poses get extra chances."""
    if not ready(): raise ValueError('Face models unavailable. Run python scripts/download_models.py.')
    try: image=_decode(data,2_000_000,4096)
    except Exception as exc: raise ValueError('Provide a valid JPEG/PNG camera frame smaller than 2 MB and 4096 pixels.') from exc
    with LOCK:
        recognizer=cv2.FaceRecognizerSF.create(str(ROOT/'sface.onnx'),'')
        attempts=[(image,False),(_clahe(image),False),(cv2.flip(image,1),True),(_clahe(cv2.flip(image,1)),True)]
        saw_face=False
        for variant,flipped in attempts:
            faces=_detect(variant,0.9)
            if len(faces)>1: raise ValueError('Exactly one clearly visible face is required.')
            if len(faces)==1:
                saw_face=True
                if min(faces[0][2:4])<80: continue
                # Embed from the variant that detected it; a flipped embedding
                # matches the flipped enrollment sample of a side pose.
                return _embed(recognizer,variant,faces[0])
        if saw_face: raise ValueError('Move closer: the face is too small.')
        raise ValueError('Exactly one clearly visible face is required.')
def embedding_samples(data):
    """Enrollment samples: original + horizontally flipped embedding.

    A student enrolled facing camera-left then looking camera-right in class
    matches the flipped sample. Falls back to the original alone if the flip
    cannot be processed; never exceeds MAX_SAMPLES.
    """
    original=embedding(data)
    try:
        image=_decode(data,2_000_000,4096)
        ok,buf=cv2.imencode('.jpg',cv2.flip(image,1))
        if not ok: raise ValueError()
        flipped=embedding(base64.b64encode(buf.tobytes()).decode())
    except Exception:
        return [original]
    return augment_samples([original],[flipped])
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
    """Detect multiple faces; return boxes and embeddings for sufficiently large faces.

    Runs detection on the photo, a CLAHE contrast variant, a flipped copy
    (side poses), and a second scale, then merges/dedupes. Embeddings are
    always taken from the original photo, and matching thresholds in app.py
    are unchanged.
    """
    if not ready(): raise ValueError('Face models unavailable.')
    try:
        image=_decode(data,12_000_000,6000)
        if image.shape[0]*image.shape[1]>24_000_000: raise ValueError()
    except Exception as exc: raise ValueError('Use a JPEG/PNG under 12 MB, 6000 pixels per side and 24 megapixels.') from exc
    h,w=image.shape[:2]; scale=min(1.,2560/max(h,w))
    def scaled(img,factor):
        s=min(scale*factor,2560/max(h,w))
        return (cv2.resize(img,(round(w*s),round(h*s))) if s!=1 else img),s
    results=[]
    with LOCK:
        recognizer=cv2.FaceRecognizerSF.create(str(ROOT/'sface.onnx'),'')
        groups=[]
        base,base_s=scaled(image,1.)
        for variant,flipped in [(base,False),(_clahe(base),False),(cv2.flip(base,1),True)]:
            rows=[]
            for face in _detect(variant,0.6):
                face=face.copy(); face[:14]/=base_s
                if flipped: face=unflip_detection(face,w)
                rows.append(face)
            groups.append(rows)
        # Second scale helps small/back-row faces when there is headroom.
        if max(h,w)<2560:
            big,big_s=scaled(image,1.5)
            if big_s>base_s:
                rows=[]
                for face in _detect(big,0.6):
                    face=face.copy(); face[:14]/=big_s; rows.append(face)
                groups.append(rows)
        detected=merge_detections(groups)
        if not detected: raise ValueError('No faces detected. Take a clearer, closer photo.')
        if len(detected)>100: raise ValueError('Use separate photos for groups of at most 100 visible faces.')
        for face in detected:
            row={'box':[round(float(x)) for x in face[:4]]}
            if min(face[2:4])<40:
                row['reason']='Face too small; take a closer photo.'
            else:
                try: row['embedding']=_embed(recognizer,image,face)
                except ValueError: row['reason']='Face embedding failed; retake the photo.'
            results.append(row)
    return {'width':w,'height':h,'faces':results}
