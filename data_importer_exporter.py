"""Модуль для импорта и экспорта данных.

Поддерживает:
- Локальный импорт из CSV/XLSX
- Импорт с Kaggle API
- Экспорт в CSV/XLSX

Классы:
    DataImporterExporter: Основной класс для работы с импортом/экспортом данных.
"""

import pandas as pd
from pathlib import Path
from typing import Tuple


class DataImporterExporter:
    """Обрабатывает операции импорта/экспорта данных.

    Attributes:
        localizer: Объект для локализации текстов
        main_app: Ссылка на главное приложение для доступа к данным
    """

    def __init__(self, localizer, main_app):
        """Инициализирует импортер/экспортер.

        Args:
            localizer: Объект локализации для получения текстов интерфейса
            main_app: Ссылка на главное приложение
        """
        self.localizer = localizer
        self.main_app = main_app

    def show_menu(self) -> Tuple[bool, pd.DataFrame]:
        """Отображает меню импорта/экспорта и обрабатывает выбор пользователя.

        Returns:
            Tuple[bool, pd.DataFrame]:
                - bool: Успешность операции
                - pd.DataFrame: Загруженные данные (пустой DataFrame при ошибке)

        Menu Options:
            1. Импорт с локального диска
            2. Импорт с Kaggle
            3. Экспорт данных
            4. Вернуться
        """
        print(f"\n{self.localizer.get_string(20)}")
        print(f"1. {self.localizer.get_string(400)}")
        print(f"2. {self.localizer.get_string(401)}")
        print(f"3. {self.localizer.get_string(402)}")
        print(f"4. {self.localizer.get_string(5)}")

        try:
            choice = int(input(f"{self.localizer.get_string(405)}: "))
            if choice == 1:
                return self._local_import()
            elif choice == 2:
                return self._kaggle_import()
            elif choice == 3:
                return self._export_data()
            return False, pd.DataFrame()
        except ValueError:
            print(self.localizer.get_string(9))
            return False, pd.DataFrame()

    def _local_import(self) -> Tuple[bool, pd.DataFrame]:
        """Загружает данные из локального файла.

        Supported Formats:
            - CSV (.csv)
            - Excel (.xlsx, .xls)

        Returns:
            Tuple[bool, pd.DataFrame]:
                - bool: Успешность операции
                - pd.DataFrame: Загруженные данные

        Raises:
            KeyboardInterrupt: При отмене операции пользователем
        """
        try:
            path = input(f"{self.localizer.get_string(21)} (с именем файла): ").strip()
            file_path = Path(path)

            if not file_path.exists():
                print(self.localizer.get_string(22).format(file_path))
                return False, pd.DataFrame()

            try:
                if file_path.suffix == ".csv":
                    df = pd.read_csv(file_path)
                elif file_path.suffix in (".xlsx", ".xls"):
                    df = pd.read_excel(file_path)
                else:
                    print(self.localizer.get_string(23))
                    return False, pd.DataFrame()

                return True, df
            except Exception as e:
                print(f"{self.localizer.get_string(25)}: {str(e)}")
                return False, pd.DataFrame()
        except KeyboardInterrupt:
            print(f"\n{self.localizer.get_string(15)}")
            return False, pd.DataFrame()

    def _kaggle_import(self):
        """Прежний CLI использует новый ограниченный импорт во временной папке."""
        from backend.jobs import kaggle
        from backend.data import read
        import io, tempfile, zipfile

        try:
            reference = input("Kaggle owner/dataset: ").strip()
            downloaded = kaggle(reference, lambda fraction, message: print(message))
            files = downloaded["files"]
            for index, name in enumerate(files, 1):
                print(f"{index}. {name}")
            index = 0 if len(files) == 1 else int(input("Номер таблицы: ")) - 1
            if not 0 <= index < len(files):
                raise ValueError("Неверный номер таблицы.")
            with tempfile.TemporaryDirectory(prefix="datalyze-cli-") as folder:
                selected = files[index]
                path = Path(folder) / Path(selected).name
                with zipfile.ZipFile(io.BytesIO(downloaded["bytes"])) as archive:
                    path.write_bytes(archive.read(selected))
                frame, _ = read(path)
                return True, frame
        except Exception as error:
            print(f"Не удалось импортировать Kaggle: {error}")
            return False, pd.DataFrame()

    def _export_data(self):
        """Экспорт всех исходных колонок без замены занятого имени."""
        from backend.data import export

        try:
            if self.main_app.df.empty:
                raise ValueError("Сначала загрузите данные.")
            path = input("Путь экспорта CSV или XLSX: ").strip()
            export(self.main_app.df, path)
            return True, self.main_app.df
        except Exception as error:
            print(f"Не удалось экспортировать данные: {error}")
            return False, pd.DataFrame()
