"""
중개사 신뢰도 모델 - 전체 파이프라인 자동 실행 스크립트
올바른 순서 (데이터 누수 방지):
0) 데이터 로드 및 기본 클렌징 (_00)
1) Train/Test Split (_01)
2) Train 기준 Z-score 계산 및 Feature 생성 (_02)
3) 모델 학습 (_03)
4) 모델 평가 (_04)
5) 최종 모델 저장 (_05)
"""

from _00_load_data import main as step00_load_data
from _01_create_target import main as step01_create_target
from _02_create_features import main as step02_create_features
from _03_train import main as step03_train
from _04_eval import main as step04_eval
from _05_save_model import main as step05_save_model


def main():
    step00_load_data()
    step01_create_target()
    step02_create_features()
    step03_train()
    step04_eval()
    step05_save_model()


if __name__ == "__main__":
    main()
