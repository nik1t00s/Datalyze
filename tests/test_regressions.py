import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from pathlib import Path
import pandas as pd
from PyQt6.QtWidgets import QApplication
from qui import MainWindow,Worker
from main import MainApplication

def test_gui_import_uses_file_without_console_input(tmp_path):
    path=tmp_path/"data.CSV"
    path.write_text("x,y\n1,2\n3,4\n",encoding="utf-8")
    success,frame=MainWindow._import_file(path)
    assert success and frame.shape==(2,2)

def test_worker_reports_failure_and_finishes():
    app=QApplication.instance() or QApplication([])
    failures=[]; finished=[]
    def fail(): raise RuntimeError("broken input")
    worker=Worker(fail)
    worker.failed.connect(failures.append)
    worker.finished.connect(lambda:finished.append(True))
    worker.run()
    assert failures==["broken input"] and finished==[True]

def test_gui_logic_constructor_never_requests_console_input(monkeypatch):
    def forbidden(*args): raise AssertionError("console input during GUI startup")
    monkeypatch.setattr("builtins.input",forbidden)
    logic=MainApplication(interactive=False)
    assert logic.df.empty

def test_preprocessing_fits_only_training_rows_and_reorders_prediction_columns():
    import numpy as np
    from sklearn.model_selection import train_test_split
    from neural_network import CancerPredictor
    frame=pd.DataFrame({'x':range(20),'group':['a','b']*10,'target':[0,1]*10})
    predictor=CancerPredictor()
    train,test,y_train,y_test=predictor.preprocess_data(frame,'target')
    raw_train,raw_test=train_test_split(frame,test_size=0.2,random_state=42)
    assert predictor.scaler.center_[0]==raw_train['x'].median()
    first,_=predictor.preprocess_data(frame[['group','x']].iloc[:1])
    second,_=predictor.preprocess_data(frame[['x','group']].iloc[:1])
    np.testing.assert_array_equal(first,second)
    assert len(train)==16 and len(test)==4

def test_prediction_form_uses_the_trained_feature_list():
    from types import SimpleNamespace
    from qui import PredictDialog
    app=QApplication.instance() or QApplication([])
    logic=SimpleNamespace(df=pd.DataFrame({'x':[1],'Risk_Level':[2],'Cancer_Type':['a']}),
                          gui_predictor=SimpleNamespace(feature_names=['x','Risk_Level']))
    dialog=PredictDialog(logic)
    assert list(dialog.inputs)==['x','Risk_Level']
    dialog.close()
