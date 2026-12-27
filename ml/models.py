"""Ba cách dự đoán số phút của một chuyến đi, cùng một kiểu gọi fit và predict."""

import numpy as np
import xgboost as xgb
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder

from ml.features import DROPOFF, HOUR, KM, NAMES, PICKUP, TYPES, WEEKDAY


class RouteMedian:
    """Mốc để so: lấy trung vị của các chuyến cũ cùng khu đón và khu trả, không cần mô hình."""

    def fit(self, x: np.ndarray, y: np.ndarray, *_) -> "RouteMedian":
        self.table = np.full((266, 266), np.nan, dtype=np.float32)
        route = x[:, PICKUP].astype(int) * 266 + x[:, DROPOFF].astype(int)
        order = np.lexsort((y, route))
        route, y = route[order], y[order]
        first = np.flatnonzero(np.r_[True, route[1:] != route[:-1]])
        size = np.diff(np.r_[first, len(route)])
        self.table.flat[route[first]] = (y[first + (size - 1) // 2] + y[first + size // 2]) / 2
        self.overall = float(np.median(y))
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        found = self.table[x[:, PICKUP].astype(int), x[:, DROPOFF].astype(int)]
        return np.where(np.isnan(found), self.overall, found)


class Linear:
    """Hồi quy tuyến tính trên log của số phút, vì kẹt xe làm chuyến đi dài ra theo tỉ lệ."""

    def __init__(self, alpha: float = 1.0) -> None:
        one_hot = OneHotEncoder(handle_unknown="ignore", dtype=np.float32)
        steps = ColumnTransformer(
            [
                ("nhóm", one_hot, [PICKUP, DROPOFF, WEEKDAY]),
                ("giờ", make_pipeline(FunctionTransformer(np.floor), one_hot), [HOUR]),
                ("km", FunctionTransformer(lambda km: np.c_[km, np.log(km + 0.5)]), [KM]),
            ]
        )
        self.model = TransformedTargetRegressor(
            make_pipeline(steps, Ridge(alpha, solver="lsqr")),
            func=np.log,
            inverse_func=np.exp,
            check_inverse=False,
        )

    def fit(self, x: np.ndarray, y: np.ndarray, *_) -> "Linear":
        self.model.fit(x, y)
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        return self.model.predict(x)


class Boosted:
    """XGBoost. Số cây được chọn bằng tháng tune: dừng khi thêm cây không còn giảm sai số."""

    def __init__(self, **params) -> None:
        # Tối ưu thẳng sai số tuyệt đối, vì đó là con số đem ra so sánh.
        self.params = {"objective": "reg:absoluteerror", "eval_metric": "mae"} | params
        self.booster: xgb.Booster | None = None

    def fit(self, x, y, x_tune, y_tune, rounds: int = 500) -> "Boosted":
        train = xgb.QuantileDMatrix(x, y, feature_types=TYPES, enable_categorical=True)
        tune = xgb.QuantileDMatrix(
            x_tune, y_tune, ref=train, feature_types=TYPES, enable_categorical=True
        )
        self.booster = xgb.train(
            self.params,
            train,
            rounds,
            evals=[(tune, "tune")],
            early_stopping_rounds=20,
            verbose_eval=50,
        )
        # Bỏ các cây sau vòng tốt nhất để file mô hình nhỏ và dự đoán nhanh.
        self.booster = self.booster[: self.booster.best_iteration + 1]
        self.booster.feature_names = NAMES
        return self

    def refit(self, x: np.ndarray, y: np.ndarray) -> "Boosted":
        """Học lại từ đầu trên dữ liệu khác, giữ nguyên tham số và số cây đã chọn."""
        again = Boosted(**self.params)
        data = xgb.QuantileDMatrix(x, y, feature_types=TYPES, enable_categorical=True)
        again.booster = xgb.train(self.params, data, self.booster.num_boosted_rounds())
        again.booster.feature_names = NAMES
        return again

    def predict(self, x: np.ndarray) -> np.ndarray:
        data = xgb.DMatrix(x, feature_names=NAMES, feature_types=TYPES, enable_categorical=True)
        return self.booster.predict(data)
