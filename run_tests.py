#!/usr/bin/env python3
"""
Запуск всех тестов проекта Legends Parma.

Использование:
    python run_tests.py              # Запустить все тесты
    python run_tests.py -v           # Подробный вывод
    python run_tests.py tests/test_totp.py  # Запустить конкретный тест
"""
import os
import sys
import unittest


def main():
    # Добавляем корень проекта в путь
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    
    # Собираем все тесты
    loader = unittest.TestLoader()
    
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if args:
        # Запустить конкретный файл: принимаются и путь (tests/test_x.py), и имя модуля (tests.test_x)
        name = args[0]
        if name.endswith(".py"):
            name = name[:-3].replace(os.sep, ".").replace("/", ".")
        suite = loader.loadTestsFromName(name)
    else:
        # Запустить все тесты из папки tests/
        suite = loader.discover('tests', pattern='test_*.py')
    
    # Запускаем
    runner = unittest.TextTestRunner(verbosity=2 if '-v' in sys.argv else 1)
    result = runner.run(suite)
    
    # Выводим результат
    print("\n" + "=" * 70)
    print(f"Результат: {len(result.failures)} провалов (assert), {len(result.errors)} ошибок (исключения)")
    print(f"Всего тестов: {result.testsRun}")
    
    if result.failures:
        print("\nПровалы (assert):")
        for test, traceback in result.failures:
            print(f"  ❌ {test}: {traceback.split(chr(10))[-2]}")
    
    if result.errors:
        print("\nОшибки (исключения):")
        for test, traceback in result.errors:
            print(f"  ❌ {test}: {traceback.split(chr(10))[-2]}")
    
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == '__main__':
    main()
