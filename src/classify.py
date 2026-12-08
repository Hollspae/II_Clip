# src/classify.py
import torch
from model import encode_image
from config import TOPK, CONFIDENCE_THRESHOLD

def classify_image(image, class_names, text_features, topk=TOPK, threshold=CONFIDENCE_THRESHOLD):
    img_feat = encode_image(image)
    with torch.no_grad():
        logits = 100.0 * img_feat @ text_features.T
        probs = logits.softmax(dim=-1)[0].cpu().numpy()
    
    order = probs.argsort()[::-1][:topk]
    
    # Проверка на уверенность (берем топ-1)
    top1_prob = probs[order[0]]
    
    if top1_prob < threshold:
        # Если не уверены, возвращаем специальный статус
        return [("не определено", float(top1_prob))] 

    # Если уверены, возвращаем список (класс, вероятность)
    return [(class_names[i], float(probs[i])) for i in order]