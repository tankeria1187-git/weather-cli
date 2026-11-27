import requests
import json
from datetime import datetime
from dotenv import load_dotenv
import os

HISTORY_FILE = 'weather_history.json'

# Загрузка API ключа из .env
load_dotenv()
API_KEY = os.getenv("WEATHER_API_KEY")

if not API_KEY:
    raise ValueError("API_KEY не найден. Проверьте файл .env")


def city_key(entry):
    """Ключ группы городов для статистики: координаты из ответа API
    (новые записи) или имя в нижнем регистре (старые записи без координат).
    'Moscow', 'Москва', 'moscow' одной точки -> один ключ, алиасы не нужны."""
    lat = entry.get('lat')
    lon = entry.get('lon')
    if lat is not None and lon is not None:
        return f"geo:{round(lat, 3)},{round(lon, 3)}"
    return f"name:{entry['city'].strip().lower()}"


def load_history():
    """Загружает историю из файла, если он существует."""
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError:
        print("Ошибка чтения файла истории. Создан новый файл.")
        return []


def save_history(history):
    """Сохраняет историю в файл."""
    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


def get_weather(city):
    """Получает погоду и сохраняет в историю."""
    url = "https://api.weatherapi.com/v1/current.json"
    params = {
        'key': API_KEY,
        'q': city,
        'lang': 'ru'
    }

    try:
        response = requests.get(url, params=params, timeout=5)

        # raise_for_status выбросит ошибку для 4xx/5xx кодов
        response.raise_for_status()
        data = response.json()

        current = data.get('current')
        if not current:
            print("В ответе API нет данных о текущей погоде.")
            return

        location = data.get('location', {})
        city_name = location.get('name') or city
        lat = location.get('lat')
        lon = location.get('lon')

        temp = current.get('temp_c')
        condition = current.get('condition', {})
        desc = condition.get('text', 'Нет описания')
        humidity = current.get('humidity', 0)
        timestamp = current.get('last_updated_epoch')

        if temp is None or timestamp is None or lat is None or lon is None:
            print("Не удалось получить необходимые данные из API.")
            return

        # Сохраняем в историю: имя + координаты (по ним склеиваются города в статистике)
        history = load_history()
        history.append({
            'city': city_name,
            'lat': lat,
            'lon': lon,
            'temp': temp,
            'desc': desc,
            'humidity': humidity,
            'timestamp': timestamp
        })
        save_history(history)

        # Выводим результат
        time_str = datetime.fromtimestamp(timestamp).strftime('%d.%m.%Y %H:%M')
        print(f"\nПогода в {city_name}:")
        print(f" Температура: {temp}°C")
        print(f" Описание: {desc}")
        print(f" Влажность: {humidity}%")
        print(f" Время запроса: {time_str}")

    except requests.exceptions.Timeout:
        print("Ошибка: запрос к API занял слишком много времени (превышен таймаут).")
    except requests.exceptions.HTTPError as e:
        status = e.response.status_code
        try:
            msg = e.response.json().get('error', {}).get('message', 'Неизвестная ошибка HTTP')
        except ValueError:
            msg = e.response.text[:200] or 'Неизвестная ошибка HTTP'

        if status == 401:
            print("Ошибка: неверный API-ключ (401). Проверьте .env файл.")
        elif status == 400:
            print(f"Город «{city}» не найден. Проверьте написание.")
        else:
            print(f"Ошибка API ({status}): {msg}")
    except requests.exceptions.RequestException as e:
        print(f"Ошибка соединения: {e}")
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")


def show_stats():
    """Показывает статистику по истории запросов.
    Города склеиваются по координатам: любой язык ввода одной точки — одна группа."""
    history = load_history()
    if not history:
        print("Нет данных для статистики.")
        return

    groups = {}
    for entry in history:
        groups.setdefault(city_key(entry), []).append(entry)

    # Находим максимальное количество запросов
    max_count = max(len(g) for g in groups.values())
    top_keys = [k for k, g in groups.items() if len(g) == max_count]

    def display_name(key):
        counts = {}
        for e in groups[key]:
            n = e['city']
            counts[n] = counts.get(n, 0) + 1
        return max(sorted(counts), key=lambda n: counts[n])

    # Средняя температура
    total_temp = sum(entry['temp'] for entry in history)
    avg_temp = total_temp / len(history)

    print("\nСТАТИСТИКА:")
    if len(top_keys) == 1:
        print(f" Самый частый город: {display_name(top_keys[0])} ({max_count} раз)")
    else:
        names = ", ".join(display_name(k) for k in top_keys)
        print(f" Самые частые города (по {max_count} раз): {names}")

    print(f" Средняя температура: {avg_temp:.1f}°C")
    print(f" Всего запросов: {len(history)}")


def main():
    """Интерактивное меню."""
    while True:
        print("\n" + "="*30)
        print("ЦЕНТР ПОГОДЫ")
        print("="*30)
        print("1. Получить погоду")
        print("2. Показать статистику")
        print("3. Выход")

        choice = input("\nВаш выбор: ").strip()

        if choice == '1':
            city = input("Введите город: ").strip()
            if city:
                get_weather(city)
            else:
                print("Город не может быть пустым!")
        elif choice == '2':
            show_stats()
        elif choice == '3':
            print("До свидания!")
            break
        else:
            print("Неверный выбор. Попробуйте снова.")


if __name__ == "__main__":
    main()
    