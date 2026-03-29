from collections import deque

tts_queues = {}
is_processing = {}
stay_mode = {}
active_text_channels = {}
active_voice_channels = {}
current_voice = {}  
current_rvc_model = {}  # 서버별 RVC 모델 (None이면 edge-tts 기본 사용)