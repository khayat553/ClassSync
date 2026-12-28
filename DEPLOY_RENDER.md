# ClassSync live deploy (Render free)

1. render.com par GitHub se sign up / log in karo.
2. New + -> Blueprint -> repo khayat553/ClassSync select karo (render.yaml auto detect hoga), ya New Web Service -> repo connect -> Build: pip install -r requirements.txt, Start: HOST=0.0.0.0 python server/app.py, Free plan.
3. Deploy dabao. Live URL milega: https://classsync-xxxx.onrender.com
4. Har GitHub push par Render autoDeploy se site khud update ho jayegi.

## Free cloud limits (sach)
- SQLite demo database ephemeral hai: restart/redeploy par data reset ho sakta hai. Asal data laptop par hi rakho.
- Ollama grading cloud par nahi chalegi (koi local model nahi): submission save hogi, grading status failed/pending rahega, koi jhoota grade nahi bane ga. Grading laptop par Ollama ke saath hi hogi.
- Face models (yunet/sface) repo mein nahi hain: app boot ho jati hai, health mein face_models=false ayega, facial attendance cloud demo par kaam nahi karegi, baaki screens chalengi.
- Free service so jati hai: pehli request par 30-60 second lag sakte hain.
