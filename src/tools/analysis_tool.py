"""
Analysis Tool for RCA Agent
Performs statistical analysis on query results
"""

import json
import logging
from typing import Optional

import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


def analyze_pareto(
    data_json: str,
    dimension_column: str,
    value_column: str,
    threshold: float = 0.8
) -> str:
    """
    Perform Pareto analysis to identify the vital few contributors.
    
    Pareto analysis (80/20 rule) identifies which dimension values contribute 
    most to the total. For example, which products drive 80% of revenue.
    
    Args:
        data_json: JSON string from a SQL query result (must have 'data' key with records)
        dimension_column: Column name containing categories/dimensions to analyze
        value_column: Column name containing numeric values to sum and rank
        threshold: Cumulative threshold (default 0.8 means find items that contribute 80%)
        
    Returns:
        JSON with ranked items, their contributions, and the vital few list
    """
    try:
        data = json.loads(data_json)
        
        if not data.get("success", False):
            return json.dumps({"error": "Input data indicates query failure", "details": data})
        
        if not data.get("data"):
            return json.dumps({"error": "No data records found in input"})
        
        df = pd.DataFrame(data["data"])
        
        if dimension_column not in df.columns:
            return json.dumps({"error": f"Column '{dimension_column}' not found. Available: {list(df.columns)}"})
        
        if value_column not in df.columns:
            return json.dumps({"error": f"Column '{value_column}' not found. Available: {list(df.columns)}"})
        
        # Sort by value descending
        df = df.sort_values(value_column, ascending=False).reset_index(drop=True)
        
        # Calculate totals and percentages
        total = df[value_column].sum()
        if total == 0:
            return json.dumps({"error": "Total value is zero, cannot calculate percentages"})
        
        df['pct_of_total'] = (df[value_column] / total * 100).round(2)
        df['cumulative_pct'] = df['pct_of_total'].cumsum().round(2)
        df['rank'] = range(1, len(df) + 1)
        
        # Find vital few (items that cumulatively reach threshold)
        vital_few_mask = df['cumulative_pct'].shift(1, fill_value=0) < (threshold * 100)
        vital_few = df[vital_few_mask][dimension_column].tolist()
        
        result = {
            "success": True,
            "analysis_type": "pareto",
            "total_value": float(total),
            "total_items": len(df),
            "threshold_used": threshold,
            "vital_few": {
                "count": len(vital_few),
                "items": vital_few[:10],  # Top 10
                "pct_of_items": round(len(vital_few) / len(df) * 100, 1),
                "pct_of_value": round(df[vital_few_mask][value_column].sum() / total * 100, 1)
            },
            "top_contributors": df[[dimension_column, value_column, 'pct_of_total', 'cumulative_pct', 'rank']].head(10).to_dict(orient='records'),
            "interpretation": f"{len(vital_few)} out of {len(df)} items ({round(len(vital_few)/len(df)*100, 1)}%) account for {threshold*100:.0f}% of the total."
        }
        
        return json.dumps(result, default=str)
        
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"Invalid JSON input: {e}"})
    except Exception as e:
        logger.error(f"Pareto analysis failed: {e}")
        return json.dumps({"error": str(e)})


def analyze_contribution(
    data_json: str,
    dimension_column: str,
    baseline_column: str,
    comparison_column: str
) -> str:
    """
    Analyze contribution of each dimension value to the total change between two periods.
    
    This helps identify which categories/dimensions drove increases or decreases.
    
    Args:
        data_json: JSON string from SQL query with baseline and comparison values
        dimension_column: Column containing dimension values (e.g., 'territory_name')
        baseline_column: Column with baseline period values
        comparison_column: Column with comparison period values
        
    Returns:
        JSON with each dimension's contribution to the total change, ranked by impact
    """
    try:
        data = json.loads(data_json)
        
        if not data.get("success", False):
            return json.dumps({"error": "Input data indicates query failure"})
        
        df = pd.DataFrame(data["data"])
        
        for col in [dimension_column, baseline_column, comparison_column]:
            if col not in df.columns:
                return json.dumps({"error": f"Column '{col}' not found. Available: {list(df.columns)}"})
        
        # Calculate changes
        df['change'] = df[comparison_column] - df[baseline_column]
        total_change = df['change'].sum()
        
        df['pct_change'] = np.where(
            df[baseline_column] != 0,
            (df['change'] / df[baseline_column] * 100).round(2),
            np.where(df['change'] > 0, float('inf'), float('-inf'))
        )
        
        # Calculate contribution to total change
        if total_change != 0:
            df['contribution_pct'] = (df['change'] / total_change * 100).round(2)
        else:
            df['contribution_pct'] = 0
        
        # Sort by absolute change
        df = df.sort_values('change', key=abs, ascending=False).reset_index(drop=True)
        df['cumulative_contribution'] = df['contribution_pct'].abs().cumsum().round(2)
        
        # Separate positive and negative contributors
        positive = df[df['change'] > 0][dimension_column].tolist()
        negative = df[df['change'] < 0][dimension_column].tolist()
        
        result = {
            "success": True,
            "analysis_type": "contribution",
            "summary": {
                "total_baseline": float(df[baseline_column].sum()),
                "total_comparison": float(df[comparison_column].sum()),
                "total_change": float(total_change),
                "total_change_pct": round(total_change / df[baseline_column].sum() * 100, 2) if df[baseline_column].sum() != 0 else 0
            },
            "direction": "increase" if total_change > 0 else "decrease",
            "positive_contributors": positive[:5],
            "negative_contributors": negative[:5],
            "contributions": df[[dimension_column, baseline_column, comparison_column, 'change', 'pct_change', 'contribution_pct']].head(15).to_dict(orient='records'),
            "interpretation": f"Total changed by {total_change:,.0f} ({round(total_change/df[baseline_column].sum()*100, 1) if df[baseline_column].sum() != 0 else 0}%). Top contributor: {df.iloc[0][dimension_column]} ({df.iloc[0]['contribution_pct']:.1f}% of change)."
        }
        
        return json.dumps(result, default=str)
        
    except Exception as e:
        logger.error(f"Contribution analysis failed: {e}")
        return json.dumps({"error": str(e)})


def detect_anomalies(
    data_json: str,
    dimension_column: str,
    value_column: str,
    method: str = "zscore",
    threshold: float = 2.0
) -> str:
    """
    Detect statistical anomalies in the data.
    
    Identifies dimension values that are unusually high or low compared to others.
    
    Args:
        data_json: JSON string from SQL query result
        dimension_column: Column with dimension values
        value_column: Column with metric values to check for anomalies
        method: Detection method - 'zscore' (default) or 'iqr'
        threshold: Z-score threshold (default 2.0) or IQR multiplier
        
    Returns:
        JSON with detected anomalies, their severity, and statistics
    """
    try:
        data = json.loads(data_json)
        
        if not data.get("success", False):
            return json.dumps({"error": "Input data indicates query failure"})
        
        df = pd.DataFrame(data["data"])
        
        if dimension_column not in df.columns or value_column not in df.columns:
            return json.dumps({"error": f"Columns not found. Available: {list(df.columns)}"})
        
        values = df[value_column].values
        mean = float(np.mean(values))
        std = float(np.std(values))
        median = float(np.median(values))
        
        anomalies = []
        
        if method == "iqr":
            q1 = np.percentile(values, 25)
            q3 = np.percentile(values, 75)
            iqr = q3 - q1
            lower = q1 - threshold * iqr
            upper = q3 + threshold * iqr
            
            for idx, row in df.iterrows():
                val = row[value_column]
                if val < lower or val > upper:
                    anomalies.append({
                        "dimension": row[dimension_column],
                        "value": float(val),
                        "expected_range": [float(lower), float(upper)],
                        "direction": "high" if val > upper else "low",
                        "severity": "high" if abs(val - median) > 2 * iqr else "medium"
                    })
        else:
            # Z-score method
            if std == 0:
                return json.dumps({"error": "Standard deviation is zero, cannot detect anomalies"})
            
            for idx, row in df.iterrows():
                val = row[value_column]
                z = (val - mean) / std
                
                if abs(z) >= threshold:
                    severity = "critical" if abs(z) >= 4 else "high" if abs(z) >= 3 else "medium"
                    anomalies.append({
                        "dimension": row[dimension_column],
                        "value": float(val),
                        "z_score": round(float(z), 2),
                        "direction": "high" if z > 0 else "low",
                        "severity": severity
                    })
        
        # Sort by severity/magnitude
        anomalies.sort(key=lambda x: abs(x.get('z_score', 0)) if 'z_score' in x else 0, reverse=True)
        
        result = {
            "success": True,
            "analysis_type": "anomaly_detection",
            "method": method,
            "threshold": threshold,
            "statistics": {
                "mean": mean,
                "std": std,
                "median": median,
                "min": float(values.min()),
                "max": float(values.max())
            },
            "total_analyzed": len(df),
            "anomaly_count": len(anomalies),
            "anomaly_rate": round(len(anomalies) / len(df) * 100, 1),
            "anomalies": anomalies[:10],
            "interpretation": f"Found {len(anomalies)} anomalies ({round(len(anomalies)/len(df)*100, 1)}% of {len(df)} items)." + (f" Most extreme: {anomalies[0]['dimension']}" if anomalies else "")
        }
        
        return json.dumps(result, default=str)
        
    except Exception as e:
        logger.error(f"Anomaly detection failed: {e}")
        return json.dumps({"error": str(e)})


def compare_periods(
    data_json: str,
    value_column: str
) -> str:
    """
    Provide summary statistics comparing values in a dataset.
    
    Use after running a query that returns period comparison data.
    
    Args:
        data_json: JSON from query result
        value_column: Column with values to summarize
        
    Returns:
        JSON with summary statistics
    """
    try:
        data = json.loads(data_json)
        
        if not data.get("success"):
            return json.dumps({"error": "Input data indicates failure"})
        
        df = pd.DataFrame(data["data"])
        
        if value_column not in df.columns:
            return json.dumps({"error": f"Column '{value_column}' not found"})
        
        values = df[value_column]
        
        result = {
            "success": True,
            "column": value_column,
            "count": len(values),
            "sum": float(values.sum()),
            "mean": float(values.mean()),
            "median": float(values.median()),
            "std": float(values.std()),
            "min": float(values.min()),
            "max": float(values.max()),
            "quartiles": {
                "25%": float(values.quantile(0.25)),
                "50%": float(values.quantile(0.5)),
                "75%": float(values.quantile(0.75))
            }
        }
        
        return json.dumps(result, default=str)
        
    except Exception as e:
        return json.dumps({"error": str(e)})
