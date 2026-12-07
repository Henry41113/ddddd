"""Plans vidéo générés en local, sans GPU, avec AnimateDiff-Lightning (ByteDance, 4 étapes)
sur la base photoréaliste SD 1.5 « epiCRealism ».

    HF_HUB_DISABLE_XET=1 python3 production/tuto_absurde/gen_clips.py            # tous les plans
    HF_HUB_DISABLE_XET=1 python3 production/tuto_absurde/gen_clips.py s5 s8      # quelques plans
    SEED=7 python3 production/tuto_absurde/gen_clips.py s5                        # autre prise

Sortie : video/tuto_absurde/clips/<plan>_<seed>.mp4 (16 images, 8 i/s, 448x768).
"""
import os, sys, time
import torch
from diffusers import AnimateDiffPipeline, MotionAdapter, EulerDiscreteScheduler
from diffusers.utils import export_to_video
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "video", "tuto_absurde", "clips")

STYLE = ", shot on smartphone, natural light, realistic photo, high detail, 4k"
SHOTS = {
    # accroche : « Si ton chien te xabab le grand monarque… »
    "s1": "close-up of a golden retriever dog sitting on a living room carpet, looking guiltily at the camera, "
          "a small shiny golden toy crown lying on the carpet next to its paws, cozy apartment, shallow depth of field",
    # « …tu dois simplement t'allo-doudou le cardigan. »
    "s2": "close-up of a cozy beige knitted wool cardigan sweater with wooden buttons and long sleeves, "
          "hanging on a coat hook on a living room wall, sleeves gently swaying, soft window light",
    # « Étape un : tu prends le cardigan par la manche gauche. »
    "s3": "flat lay, top-down view of an empty beige knitted wool cardigan lying flat on a wooden table, "
          "nobody, one sleeve slowly lifting up, still life, product photography",
    # « Tu le plistronnes trois fois, dans le sens du fromage. »
    "s4": "still life, top-down flat lay of a beige knitted wool cardigan twisted into a rope spiral on a "
          "wooden kitchen table, a wedge of yellow cheese next to it, nobody, slowly rotating",
    # « Étape deux : cardigan sur la tête, et tu fixes ton chien droit dans les genoux. »
    "s5": "point of view shot looking down at a golden retriever dog sitting on a living room carpet and staring "
          "up into the camera, beige knitted wool fabric hanging over the top edge of the frame",
    # « Il va te dé-xababer tout doucement. »
    "s6": "close-up of a golden retriever dog slowly tilting its head to the side, looking curiously at the camera, living room",
    # « Et voilà : grand monarque récupéré. »
    "s7": "a small shiny golden crown resting on top of a neatly folded beige knitted cardigan on a living room "
          "carpet, a happy golden retriever dog lying next to it, warm sunlight, slow camera push in",
    # « Par contre, si c'est le chat qui te xabab… »
    "s8": "close-up of a grey cat staring directly into the camera with a suspicious look, "
          "dim moody lighting, living room at night",
}


def main():
    torch.set_num_threads(os.cpu_count())
    os.makedirs(OUT, exist_ok=True)
    seed = int(os.environ.get("SEED", "42"))
    names = sys.argv[1:] or list(SHOTS)

    adapter = MotionAdapter()
    ckpt = hf_hub_download("ByteDance/AnimateDiff-Lightning", "animatediff_lightning_4step_diffusers.safetensors")
    adapter.load_state_dict(load_file(ckpt, device="cpu"))
    from huggingface_hub import snapshot_download
    base = snapshot_download("emilianJR/epiCRealism", allow_patterns=[
        "*.json", "*.txt", "tokenizer/*", "unet/diffusion_pytorch_model.safetensors",
        "vae/diffusion_pytorch_model.safetensors", "text_encoder/model.safetensors"])
    pipe = AnimateDiffPipeline.from_pretrained(base, motion_adapter=adapter, torch_dtype=torch.float32,
                                               safety_checker=None, feature_extractor=None)
    pipe.scheduler = EulerDiscreteScheduler.from_config(pipe.scheduler.config, timestep_spacing="trailing",
                                                        beta_schedule="linear")
    pipe.vae.enable_slicing()

    for n in names:
        t = time.time()
        frames = pipe(prompt=SHOTS[n] + STYLE, guidance_scale=1.0, num_inference_steps=4,
                      num_frames=16, width=448, height=768,
                      generator=torch.Generator("cpu").manual_seed(seed)).frames[0]
        path = os.path.join(OUT, f"{n}_{seed}.mp4")
        export_to_video(frames, path, fps=8)
        frames[8].save(path.replace(".mp4", ".jpg"))
        print(f"{n}: {time.time() - t:.0f} s -> {path}", flush=True)


if __name__ == "__main__":
    main()
