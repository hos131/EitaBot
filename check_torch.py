import torch
print(torch.cuda.is_available())      # True 나와야 정상
print(torch.cuda.get_device_name(0))  # 4060 Ti 출력되어야 정상