import numpy as np
import pandas as pd
import pickle
import os
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from xgboost import XGBRegressor


def generate_synthetic_data(n_samples=10000, seed=42):
    """
    Generate realistic synthetic delivery data.
    
    The key insight: delivery time is NOT just distance/speed.
    Hour of day, day of week, gated complexes, and package weight
    all affect actual delivery time. This is what the model learns.
    """
    np.random.seed(seed)

    # Feature generation
    # Real-world distribution: 70% orders are 1-7km, 20% are 7-15km, 10% are 15-25km
    short = np.random.uniform(1, 7, int(n_samples * 0.7))
    medium = np.random.uniform(7, 15, int(n_samples * 0.2))
    long = np.random.uniform(15, 25, n_samples - len(short) - len(medium))
    distance_km = np.concatenate([short, medium, long])
    np.random.shuffle(distance_km)
    hour_of_day = np.random.randint(0, 24, n_samples)
    day_of_week = np.random.randint(0, 7, n_samples)  # 0=Monday, 6=Sunday
    weight_kg = np.random.uniform(0.2, 10, n_samples)
    is_gated = np.random.choice([0, 1], n_samples, p=[0.6, 0.4])
    agent_speed_kmh = np.random.uniform(15, 35, n_samples)

    # ---- Build realistic delivery time ----
    
    # Base time: distance / speed (in seconds)
    base_time = (distance_km / agent_speed_kmh) * 3600

    # Traffic multiplier based on hour
    # Rush hours: 8-10am (1.3-1.6x), 5-8pm (1.4-1.8x)
    # Night: 10pm-6am (0.8x, empty roads)
    traffic_multiplier = np.ones(n_samples)
    for i in range(n_samples):
        h = hour_of_day[i]
        if 8 <= h <= 10:
            traffic_multiplier[i] = np.random.uniform(1.3, 1.6)
        elif 17 <= h <= 20:
            traffic_multiplier[i] = np.random.uniform(1.4, 1.8)
        elif 12 <= h <= 14:
            traffic_multiplier[i] = np.random.uniform(1.1, 1.3)
        elif 22 <= h or h <= 6:
            traffic_multiplier[i] = np.random.uniform(0.75, 0.9)
        else:
            traffic_multiplier[i] = np.random.uniform(0.95, 1.15)

    # Weekend adjustment — slightly less traffic
    weekend_factor = np.where(day_of_week >= 5, 0.9, 1.0)

    # Gate delay — 2 to 5 minutes for gated complexes
    gate_delay = is_gated * np.random.uniform(120, 300, n_samples)

    # Weight penalty — heavy packages slow riders slightly
    weight_penalty = np.where(weight_kg > 5, weight_kg * 8, 0)

    # Random noise — real world is messy
    noise = np.random.normal(0, 60, n_samples)

    # Final delivery time in seconds
    actual_seconds = (
        base_time * traffic_multiplier * weekend_factor
        + gate_delay
        + weight_penalty
        + noise
    )

    # Clamp to realistic range (minimum 2 min, maximum 2 hours)
    actual_seconds = np.clip(actual_seconds, 120, 7200)

    df = pd.DataFrame({
        "distance_km": np.round(distance_km, 2),
        "hour_of_day": hour_of_day,
        "day_of_week": day_of_week,
        "weight_kg": np.round(weight_kg, 2),
        "is_gated": is_gated,
        "agent_speed_kmh": np.round(agent_speed_kmh, 1),
        "actual_seconds": np.round(actual_seconds).astype(int)
    })

    return df


def train_model():
    """
    Train ETA prediction model.
    Compare linear regression baseline vs XGBoost.
    Save the better model.
    """
    print("Generating synthetic data...")
    df = generate_synthetic_data()
    print(f"Dataset: {len(df)} rows, {len(df.columns)} columns")
    print(f"\nSample data:\n{df.head()}")
    print(f"\nDelivery time stats (seconds):")
    print(f"  Mean: {df['actual_seconds'].mean():.0f}s ({df['actual_seconds'].mean()/60:.1f} min)")
    print(f"  Min:  {df['actual_seconds'].min():.0f}s")
    print(f"  Max:  {df['actual_seconds'].max():.0f}s")

    # Features and target
    features = ["distance_km", "hour_of_day", "day_of_week", "weight_kg", "is_gated", "agent_speed_kmh"]
    X = df[features]
    y = df["actual_seconds"]

    # Train/test split
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    print(f"\nTrain: {len(X_train)} rows, Test: {len(X_test)} rows")

    # --- Baseline: naive distance/speed ---
    naive_pred = (X_test["distance_km"] / X_test["agent_speed_kmh"]) * 3600
    naive_mae = mean_absolute_error(y_test, naive_pred)
    print(f"\n--- Naive (distance/speed) ---")
    print(f"MAE: {naive_mae:.0f}s ({naive_mae/60:.1f} min)")

    # --- Model 1: Linear Regression ---
    lr = LinearRegression()
    lr.fit(X_train, y_train)
    lr_pred = lr.predict(X_test)
    lr_mae = mean_absolute_error(y_test, lr_pred)
    print(f"\n--- Linear Regression ---")
    print(f"MAE: {lr_mae:.0f}s ({lr_mae/60:.1f} min)")

    # --- Model 2: XGBoost ---
    xgb = XGBRegressor(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.1,
        random_state=42
    )
    xgb.fit(X_train, y_train)
    xgb_pred = xgb.predict(X_test)
    xgb_mae = mean_absolute_error(y_test, xgb_pred)
    print(f"\n--- XGBoost ---")
    print(f"MAE: {xgb_mae:.0f}s ({xgb_mae/60:.1f} min)")

    # --- Comparison ---
    print(f"\n{'='*40}")
    print(f"RESULTS COMPARISON")
    print(f"{'='*40}")
    print(f"Naive (distance/speed): {naive_mae:.0f}s ({naive_mae/60:.1f} min)")
    print(f"Linear Regression:      {lr_mae:.0f}s ({lr_mae/60:.1f} min)")
    print(f"XGBoost:                {xgb_mae:.0f}s ({xgb_mae/60:.1f} min)")
    print(f"XGBoost improvement over naive: {((naive_mae - xgb_mae) / naive_mae * 100):.1f}%")

    # --- Feature importance ---
    print(f"\nFeature Importance (XGBoost):")
    importance = dict(zip(features, xgb.feature_importances_))
    for feat, imp in sorted(importance.items(), key=lambda x: x[1], reverse=True):
        bar = "█" * int(imp * 50)
        print(f"  {feat:20s} {imp:.3f} {bar}")

    # Save the best model
    model_path = os.path.join(os.path.dirname(__file__), "eta_model.pkl")
    with open(model_path, "wb") as f:
        pickle.dump(xgb, f)
    print(f"\nModel saved to {model_path}")

    return xgb


if __name__ == "__main__":
    train_model()