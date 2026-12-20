from app.services.ai_service import _contains_crisis_language

def calculate_risk_score(nlp_score: float, vocal_score: float | None = None, case_history_score: float = 0.0, follow_up_score: float = 0.0, text_content: str = "") -> dict:
    """
    Calculates an AI-assisted decision-support risk score.
    nlp_score: 0.0 to 1.0
    vocal_score: 0.0 to 1.0 (optional)
    case_history_score: 0.0 to 1.0
    follow_up_score: 0.0 to 1.0
    """
    # 1. Base weights
    if vocal_score is not None:
        weights = {"nlp": 0.35, "vocal": 0.30, "history": 0.20, "follow_up": 0.15}
    else:
        weights = {"nlp": 0.50, "vocal": 0.0, "history": 0.30, "follow_up": 0.20}
        vocal_score = 0.0

    # 2. Weighted Score
    raw_score = (
        nlp_score * weights["nlp"] +
        vocal_score * weights["vocal"] +
        case_history_score * weights["history"] +
        follow_up_score * weights["follow_up"]
    )
    
    score_out_of_100 = int(raw_score * 100)
    
    # 3. Crisis Override
    is_crisis = _contains_crisis_language(text_content)
    if is_crisis:
        score_out_of_100 = max(85, score_out_of_100)
        
    # 4. Tier Determination
    if score_out_of_100 < 40:
        tier = "low"
    elif score_out_of_100 < 65:
        tier = "moderate"
    elif score_out_of_100 < 85:
        tier = "high"
    else:
        tier = "critical"
        
    # Clean up attribution for non-zero weights
    attribution = []
    if is_crisis:
        attribution.append({"feature": "CRISIS OVERRIDE", "contribution": 1.0})
    else:
        if weights["nlp"] > 0:
            attribution.append({"feature": "Text sentiment (NLP)", "contribution": nlp_score * weights["nlp"]})
        if weights["vocal"] > 0:
            attribution.append({"feature": "Vocal biomarker", "contribution": vocal_score * weights["vocal"]})
        if weights["history"] > 0:
            attribution.append({"feature": "Case history", "contribution": case_history_score * weights["history"]})
        if weights["follow_up"] > 0:
            attribution.append({"feature": "Follow-up consistency", "contribution": follow_up_score * weights["follow_up"]})
            
    return {
        "score": score_out_of_100,
        "tier": tier,
        "is_crisis": is_crisis,
        "attribution": attribution
    }
