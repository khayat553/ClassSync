let stream;
export async function startCamera(video,group=false){
 stopCamera();if(!navigator.mediaDevices?.getUserMedia)throw new Error('Camera requires localhost or HTTPS and browser permission.');
 stream=await navigator.mediaDevices.getUserMedia({video:{width:{ideal:group?1920:640},height:{ideal:group?1080:480},facingMode:group?'environment':'user'},audio:false});video.srcObject=stream;await video.play();
}
export function stopCamera(){stream?.getTracks().forEach(track=>track.stop());stream=null;}
export function capture(video,maxWidth=640){if(!video.videoWidth)throw new Error('Start the camera first.');const canvas=document.createElement('canvas');canvas.width=Math.min(maxWidth,video.videoWidth);canvas.height=Math.round(video.videoHeight*canvas.width/video.videoWidth);canvas.getContext('2d').drawImage(video,0,0,canvas.width,canvas.height);return canvas.toDataURL('image/jpeg',0.85);}
window.addEventListener('pagehide',stopCamera);
