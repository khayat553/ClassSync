import numpy as np
import faces

def row(x,y,w,h,score=0.9):
    r=np.zeros(15); r[:4]=[x,y,w,h]; r[14]=score; return r

def test_iou():
    assert faces.iou([0,0,10,10],[0,0,10,10])==1
    assert faces.iou([0,0,10,10],[20,20,10,10])==0
    assert 0<faces.iou([0,0,10,10],[5,0,10,10])<1

def test_merge_dedupes_same_face_across_variants_keeps_best_score():
    merged=faces.merge_detections([[row(0,0,100,100,0.8)],[row(4,3,100,100,0.95)],[row(300,0,100,100,0.7)]])
    assert len(merged)==2
    assert merged[0][14]==0.95  # higher-score copy of the overlapped face wins

def test_merge_empty_and_none_groups():
    assert faces.merge_detections([[],None])==[]

def test_unflip_detection_mirrors_box_and_swaps_landmark_pairs():
    r=row(10,20,40,50,0.9)
    r[4:14]=[15,30, 45,30, 30,40, 18,55, 42,55]  # R-eye L-eye nose R-mouth L-mouth in flipped image
    out=faces.unflip_detection(r,100)
    assert out[0]==50 and out[1]==20 and out[2]==40
    assert list(out[4:6])==[55,30]   # was left-eye at x=45 -> now right-eye slot
    assert list(out[6:8])==[85,30]
    assert list(out[8:10])==[70,40]  # nose mirrored, slot unchanged
    assert list(out[10:12])==[58,55]
    assert list(out[12:14])==[82,55]

def test_augment_samples_respects_cap_and_dedupes():
    existing=[[float(i)] for i in range(9)]
    out=faces.augment_samples(existing,[[100.],[101.],[100.]])
    assert len(out)==10 and out[-1]==[100.]  # augmented extras dropped, originals kept
    assert faces.augment_samples([[1.]],[[1.],[2.]])==[[1.],[2.]]

def test_embedding_samples_falls_back_when_flip_unprocessable(monkeypatch):
    monkeypatch.setattr(faces,'embedding',lambda _: [1.,0.])
    # 'fixture' is not a decodable image, so only the original sample is kept
    assert faces.embedding_samples('fixture')==[[1.,0.]]
