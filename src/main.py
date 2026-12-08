# src/main.py
import sys
from pathlib import Path
from PIL import Image
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import SEASON_DIR, AERIAL_DIR, AERIAL_ALL_DIR, CSV_DIR, CONFIDENCE_THRESHOLD
from prompts import SEASON_PROMPTS, AERIAL_PROMPTS
from model import encode_text_prompts
from classify import classify_image
from io_utils import list_images, write_csv


def run_task(name, folder, prompts, csv_name, expected_class_from_folder=True):
    class_names, text_features = encode_text_prompts(prompts)
    files = list_images(folder)
    
    print(f"\n=== {name}: {len(files)} файлов ===")
    rows = []
    
    # Статистика
    correct_count = 0
    total_count = 0
    uncertain_count = 0
    
    for path in files:
        try:
            # Если тестируем на папках, где имя папки = правильный класс
            ground_truth = path.parent.name if expected_class_from_folder else "unknown"
            results = classify_image(Image.open(path).convert("RGB"), class_names, text_features)
            
            # Берем топ-1 результат
            pred_class, pred_prob = results[0]
            
            # Формируем красивую строку для вывода
            if pred_class == "не определено":
                line = f"??? (уверенность {pred_prob:.2f})"
                uncertain_count += 1
            else:
                line = f"{pred_class} (уверенность {pred_prob:.2f})"
            
            # Подсчет метрик (только если мы знаем правильный ответ)
            is_correct = "N/A"
            if expected_class_from_folder:
                total_count += 1
                if pred_class == ground_truth:
                    is_correct = "ВЕРНО"
                    correct_count += 1
                elif pred_class != "не определено":
                    is_correct = "НЕВЕРНО"
                else:
                    is_correct = "НЕ ОПРЕДЕЛЕНО"
            
            print(f"{path.name:30s} -> {line} [{is_correct}]")
            
            # Запись в CSV
            row = {
                "file": path.name,
                "predicted_class": pred_class,
                "confidence": round(pred_prob, 4),
                "is_correct": is_correct,
                "ground_truth": ground_truth
            }
            # Добавляем топ-2 и топ-3, если они есть
            if len(results) > 1:
                row["top2"] = results[1][0]
                row["top2_prob"] = round(results[1][1], 4)
                
            rows.append(row)
            
        except Exception as e:
            print(f"{path.name:30s} -> ОШИБКА: {e}")
            continue

    write_csv(rows, CSV_DIR / csv_name)
    
    # Вывод итогов
    if expected_class_from_folder and total_count > 0:
        accuracy = (correct_count / total_count) * 100
        print(f"\n--- ИТОГИ ДЛЯ {name} ---")
        print(f"Всего: {total_count}")
        print(f"Верно: {correct_count}")
        print(f"Неверно: {total_count - correct_count - uncertain_count}")
        print(f"Не определено (низкая уверенность): {uncertain_count}")
        print(f"Точность (Accuracy): {accuracy:.2f}%")


def analyze_images(input_path):
    """
    Анализирует одно изображение или все изображения в папке.
    Выводит результат в виде таблицы: Время года | Объект.
    """
    input_path = Path(input_path)
    
    # Определяем, что нам передали: файл или папку
    if input_path.is_file():
        files = [input_path]
    elif input_path.is_dir():
        files = list_images(input_path)
    else:
        print(f"Ошибка: Путь {input_path} не найден.")
        return

    if not files:
        print(f"В папке {input_path} не найдено изображений.")
        return

    print(f"\nНачинаем анализ. Найдено файлов: {len(files)}")
    
    # Заранее загружаем текстовые признаки (это экономит время в цикле)
    season_names, season_features = encode_text_prompts(SEASON_PROMPTS)
    aerial_names, aerial_features = encode_text_prompts(AERIAL_PROMPTS)

    # Печатаем заголовок таблицы один раз
    print("\n" + "=" * 90)
    print(f"{'Файл':<35} | {'Время года':<20} | {'Объект':<20}")
    print("=" * 90)

    for path in files:
        try:
            image = Image.open(path).convert("RGB")
            
            # 1. Анализ сезона
            season_results = classify_image(image, season_names, season_features)
            season_pred, season_prob = season_results[0]
            
            # 2. Анализ объекта (ландшафта)
            aerial_results = classify_image(image, aerial_names, aerial_features)
            aerial_pred, aerial_prob = aerial_results[0]

            # Форматируем строки (сокращаем имя файла, если оно слишком длинное)
            file_name = path.name[:33] + "..." if len(path.name) > 35 else path.name
            
            season_str = "не определено" if season_pred == "не определено" else f"{season_pred} ({season_prob:.2f})"
            aerial_str = "не определено" if aerial_pred == "не определено" else f"{aerial_pred} ({aerial_prob:.2f})"

            print(f"{file_name:<35} | {season_str:<20} | {aerial_str:<20}")
            
        except Exception as e:
            print(f"{path.name:<35} | ОШИБКА: {e}")

    print("=" * 90)


if __name__ == "__main__":
    # === 1. ТЕСТ СЕЗОНОВ (с подсчетом точности) ===
    run_task(
        name="Время года (тест)", 
        folder=SEASON_DIR, 
        prompts=SEASON_PROMPTS, 
        csv_name="season_test_results.csv", 
        expected_class_from_folder=True
    )

    # === 2. ТЕСТ ЛАНДШАФТОВ (с подсчетом точности) ===
    run_task(
        name="Ландшафт (тест)", 
        folder=AERIAL_DIR, 
        prompts=AERIAL_PROMPTS, 
        csv_name="aerial_test_results.csv", 
        expected_class_from_folder=True
    )
    
    # === 3. АНАЛИЗ ПАПКИ С КАРТИНКАМИ ===
    # Укажите путь к папке (например, data/aerial_all), чтобы прогнать все картинки из нее.
    # Или укажите путь к конкретному файлу, если хотите проверить только одно фото.
    
    # Пример 1: Прогнать все картинки из папки aerial_all
    folder_to_analyze = AERIAL_ALL_DIR 
    
    # Пример 2: Прогнать одну конкретную картинку (раскомментируйте, если нужно)
    # folder_to_analyze = ROOT / "data" / "aerial_all" / "ваша_картинка.jpg"
    
    analyze_images(folder_to_analyze)