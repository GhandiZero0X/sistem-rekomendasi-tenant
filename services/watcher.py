# services/watcher.py
import os
import time
import pandas as pd
from watchdog.events import PatternMatchingEventHandler
from watchdog.observers import Observer

from utils.config import get_data_dir, get_raw_tenant_path, get_snapshot_tenant_path


class TenantFileHandler(PatternMatchingEventHandler):
    def __init__(self):
        super().__init__(
            patterns=["*processed_tenant_data.csv"], ignore_directories=True
        )

    def on_modified(self, event):
        print("📂 Dataset tenant berubah, sinkronisasi engine ML...")

        max_retries = 5
        delay = 0.5
        raw_path = get_raw_tenant_path()
        snap_path = get_snapshot_tenant_path()

        for attempt in range(max_retries):
            try:
                from controllers.algoritmaController import reload_engine
                from controllers.dataController import dataset_changed
                from services.preprocessing import _PREPROCESS_LOCK

                with _PREPROCESS_LOCK:
                    df_raw = pd.read_csv(raw_path)
                    if os.path.exists(snap_path):
                        df_last = pd.read_csv(snap_path)
                        if not dataset_changed(df_raw, df_last):
                            break
                    reload_engine(force_preprocess=False)

                print(
                    f"✅ Sinkronisasi preprocessing & ML engine selesai (via watcher) setelah percobaan ke-{attempt + 1}"
                )
                break
            except Exception as e:
                print(f"⚠️ Gagal baca/sinkronisasi (percobaan {attempt + 1}): {e}")
                time.sleep(delay)
        else:
            print("❌ Gagal sinkronisasi setelah beberapa percobaan.")


def start_watcher():
    data_dir = get_data_dir()
    event_handler = TenantFileHandler()
    observer = Observer()
    observer.schedule(event_handler, data_dir, recursive=False)
    observer.start()
    print(f"👀 Watcher aktif, monitor perubahan dataset di {data_dir}...")
    return observer
