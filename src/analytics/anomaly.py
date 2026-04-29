"""
Anomaly Detection Engine
Identifies statistically significant deviations in metrics
"""

import pandas as pd
import numpy as np
from scipy import stats
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class AnomalyType(Enum):
    """Types of anomalies."""
    STATISTICAL = "statistical"    # Z-score based
    THRESHOLD = "threshold"        # Fixed threshold based
    CHANGE_POINT = "change_point"  # Structural break
    OUTLIER = "outlier"           # IQR based


class AnomalySeverity(Enum):
    """Severity levels for anomalies."""
    LOW = "low"           # 1-2 sigma
    MEDIUM = "medium"     # 2-3 sigma
    HIGH = "high"         # 3+ sigma
    CRITICAL = "critical" # 4+ sigma


@dataclass
class Anomaly:
    """Detected anomaly."""
    dimension_value: Any
    metric_value: float
    expected_value: float
    deviation: float
    z_score: float
    p_value: float
    anomaly_type: AnomalyType
    severity: AnomalySeverity
    description: str


@dataclass
class AnomalyResult:
    """Result of anomaly detection."""
    anomalies: List[Anomaly]
    total_analyzed: int
    anomaly_count: int
    threshold_used: float
    method: str
    statistics: Dict[str, float]


class AnomalyDetector:
    """
    Anomaly Detection Engine.
    
    Supports multiple detection methods:
    - Z-score: Statistical deviation from mean
    - IQR: Interquartile range outliers
    - Modified Z-score: Robust to outliers
    - Threshold: Fixed percentage deviation
    """
    
    def __init__(
        self,
        z_threshold: float = 2.0,
        iqr_multiplier: float = 1.5,
        pct_threshold: float = 0.2
    ):
        """
        Initialize anomaly detector.
        
        Args:
            z_threshold: Z-score threshold for anomalies (default 2.0)
            iqr_multiplier: IQR multiplier for outliers (default 1.5)
            pct_threshold: Percentage deviation threshold (default 20%)
        """
        self.z_threshold = z_threshold
        self.iqr_multiplier = iqr_multiplier
        self.pct_threshold = pct_threshold
    
    def detect_zscore(
        self,
        df: pd.DataFrame,
        dimension_column: str,
        value_column: str,
        threshold: Optional[float] = None
    ) -> AnomalyResult:
        """
        Detect anomalies using Z-score method.
        
        Args:
            df: DataFrame with dimension and value columns
            dimension_column: Column containing dimension values
            value_column: Column containing metric values
            threshold: Z-score threshold (default from init)
            
        Returns:
            AnomalyResult with detected anomalies
        """
        threshold = threshold or self.z_threshold
        
        values = df[value_column].values
        mean = np.mean(values)
        std = np.std(values)
        
        if std == 0:
            logger.warning("Standard deviation is zero, cannot detect Z-score anomalies")
            return AnomalyResult(
                anomalies=[],
                total_analyzed=len(df),
                anomaly_count=0,
                threshold_used=threshold,
                method="z-score",
                statistics={"mean": mean, "std": std}
            )
        
        anomalies = []
        for idx, row in df.iterrows():
            value = row[value_column]
            z_score = (value - mean) / std
            
            if abs(z_score) >= threshold:
                # Calculate two-tailed p-value
                p_value = 2 * (1 - stats.norm.cdf(abs(z_score)))
                
                # Determine severity
                severity = self._get_severity(abs(z_score))
                
                anomalies.append(Anomaly(
                    dimension_value=row[dimension_column],
                    metric_value=value,
                    expected_value=mean,
                    deviation=value - mean,
                    z_score=z_score,
                    p_value=p_value,
                    anomaly_type=AnomalyType.STATISTICAL,
                    severity=severity,
                    description=f"{row[dimension_column]}: {value:,.0f} is {abs(z_score):.1f} standard deviations from mean ({mean:,.0f})"
                ))
        
        # Sort by absolute z-score
        anomalies.sort(key=lambda x: abs(x.z_score), reverse=True)
        
        return AnomalyResult(
            anomalies=anomalies,
            total_analyzed=len(df),
            anomaly_count=len(anomalies),
            threshold_used=threshold,
            method="z-score",
            statistics={
                "mean": mean,
                "std": std,
                "min": np.min(values),
                "max": np.max(values),
                "median": np.median(values)
            }
        )
    
    def detect_iqr(
        self,
        df: pd.DataFrame,
        dimension_column: str,
        value_column: str,
        multiplier: Optional[float] = None
    ) -> AnomalyResult:
        """
        Detect anomalies using IQR (Interquartile Range) method.
        
        More robust to existing outliers than Z-score.
        
        Args:
            df: DataFrame with dimension and value columns
            dimension_column: Column containing dimension values
            value_column: Column containing metric values
            multiplier: IQR multiplier (default from init)
            
        Returns:
            AnomalyResult with detected anomalies
        """
        multiplier = multiplier or self.iqr_multiplier
        
        values = df[value_column].values
        q1 = np.percentile(values, 25)
        q3 = np.percentile(values, 75)
        iqr = q3 - q1
        
        lower_bound = q1 - multiplier * iqr
        upper_bound = q3 + multiplier * iqr
        
        median = np.median(values)
        
        anomalies = []
        for idx, row in df.iterrows():
            value = row[value_column]
            
            if value < lower_bound or value > upper_bound:
                # Calculate a pseudo z-score for ranking
                if iqr > 0:
                    deviation_iqr = (value - median) / iqr
                else:
                    deviation_iqr = 0
                
                severity = self._get_severity_iqr(abs(deviation_iqr), multiplier)
                
                anomalies.append(Anomaly(
                    dimension_value=row[dimension_column],
                    metric_value=value,
                    expected_value=median,
                    deviation=value - median,
                    z_score=deviation_iqr,  # IQR-based
                    p_value=0.0,  # Not applicable for IQR
                    anomaly_type=AnomalyType.OUTLIER,
                    severity=severity,
                    description=f"{row[dimension_column]}: {value:,.0f} is outside IQR bounds [{lower_bound:,.0f}, {upper_bound:,.0f}]"
                ))
        
        # Sort by deviation magnitude
        anomalies.sort(key=lambda x: abs(x.deviation), reverse=True)
        
        return AnomalyResult(
            anomalies=anomalies,
            total_analyzed=len(df),
            anomaly_count=len(anomalies),
            threshold_used=multiplier,
            method="iqr",
            statistics={
                "q1": q1,
                "q3": q3,
                "iqr": iqr,
                "median": median,
                "lower_bound": lower_bound,
                "upper_bound": upper_bound
            }
        )
    
    def detect_modified_zscore(
        self,
        df: pd.DataFrame,
        dimension_column: str,
        value_column: str,
        threshold: float = 3.5
    ) -> AnomalyResult:
        """
        Detect anomalies using Modified Z-score (MAD-based).
        
        Uses Median Absolute Deviation instead of standard deviation.
        More robust to outliers than standard Z-score.
        
        Args:
            df: DataFrame with dimension and value columns
            dimension_column: Column containing dimension values
            value_column: Column containing metric values
            threshold: Modified Z-score threshold (default 3.5)
            
        Returns:
            AnomalyResult with detected anomalies
        """
        values = df[value_column].values
        median = np.median(values)
        mad = np.median(np.abs(values - median))
        
        # Consistency constant for normal distribution
        k = 1.4826
        
        if mad == 0:
            logger.warning("MAD is zero, cannot detect modified Z-score anomalies")
            return AnomalyResult(
                anomalies=[],
                total_analyzed=len(df),
                anomaly_count=0,
                threshold_used=threshold,
                method="modified-z-score",
                statistics={"median": median, "mad": mad}
            )
        
        anomalies = []
        for idx, row in df.iterrows():
            value = row[value_column]
            modified_z = (value - median) / (k * mad)
            
            if abs(modified_z) >= threshold:
                severity = self._get_severity(abs(modified_z) / 1.75)  # Scale for modified z
                
                anomalies.append(Anomaly(
                    dimension_value=row[dimension_column],
                    metric_value=value,
                    expected_value=median,
                    deviation=value - median,
                    z_score=modified_z,
                    p_value=0.0,
                    anomaly_type=AnomalyType.STATISTICAL,
                    severity=severity,
                    description=f"{row[dimension_column]}: {value:,.0f} has modified Z-score of {modified_z:.1f}"
                ))
        
        anomalies.sort(key=lambda x: abs(x.z_score), reverse=True)
        
        return AnomalyResult(
            anomalies=anomalies,
            total_analyzed=len(df),
            anomaly_count=len(anomalies),
            threshold_used=threshold,
            method="modified-z-score",
            statistics={
                "median": median,
                "mad": mad,
                "scaled_mad": k * mad
            }
        )
    
    def detect_vs_baseline(
        self,
        df: pd.DataFrame,
        dimension_column: str,
        current_column: str,
        baseline_column: str,
        threshold: Optional[float] = None
    ) -> AnomalyResult:
        """
        Detect anomalies by comparing current values to baseline.
        
        Args:
            df: DataFrame with dimension and value columns
            dimension_column: Column containing dimension values
            current_column: Column with current period values
            baseline_column: Column with baseline period values
            threshold: Percentage deviation threshold (default from init)
            
        Returns:
            AnomalyResult with detected anomalies
        """
        threshold = threshold or self.pct_threshold
        
        anomalies = []
        for idx, row in df.iterrows():
            current = row[current_column]
            baseline = row[baseline_column]
            
            if baseline == 0:
                if current != 0:
                    pct_change = np.inf if current > 0 else -np.inf
                else:
                    continue
            else:
                pct_change = (current - baseline) / baseline
            
            if abs(pct_change) >= threshold:
                # Calculate pseudo z-score for severity
                z_equiv = abs(pct_change) / 0.1  # 10% = 1 sigma equivalent
                severity = self._get_severity(z_equiv)
                
                anomalies.append(Anomaly(
                    dimension_value=row[dimension_column],
                    metric_value=current,
                    expected_value=baseline,
                    deviation=current - baseline,
                    z_score=pct_change * 10,  # Scale for display
                    p_value=0.0,
                    anomaly_type=AnomalyType.THRESHOLD,
                    severity=severity,
                    description=f"{row[dimension_column]}: {pct_change*100:+.1f}% change ({baseline:,.0f} → {current:,.0f})"
                ))
        
        anomalies.sort(key=lambda x: abs(x.deviation), reverse=True)
        
        return AnomalyResult(
            anomalies=anomalies,
            total_analyzed=len(df),
            anomaly_count=len(anomalies),
            threshold_used=threshold,
            method="baseline-comparison",
            statistics={
                "threshold_pct": threshold * 100,
                "total_baseline": df[baseline_column].sum(),
                "total_current": df[current_column].sum()
            }
        )
    
    def _get_severity(self, z_score: float) -> AnomalySeverity:
        """Get severity level from Z-score."""
        if z_score >= 4:
            return AnomalySeverity.CRITICAL
        elif z_score >= 3:
            return AnomalySeverity.HIGH
        elif z_score >= 2:
            return AnomalySeverity.MEDIUM
        else:
            return AnomalySeverity.LOW
    
    def _get_severity_iqr(self, iqr_deviation: float, multiplier: float) -> AnomalySeverity:
        """Get severity level from IQR deviation."""
        if iqr_deviation >= 3 * multiplier:
            return AnomalySeverity.CRITICAL
        elif iqr_deviation >= 2 * multiplier:
            return AnomalySeverity.HIGH
        elif iqr_deviation >= multiplier:
            return AnomalySeverity.MEDIUM
        else:
            return AnomalySeverity.LOW
    
    def get_anomaly_summary(self, result: AnomalyResult) -> Dict[str, Any]:
        """
        Generate summary of anomaly detection results.
        
        Args:
            result: AnomalyResult from detection
            
        Returns:
            Dictionary with summary and insights
        """
        severity_counts = {}
        for anomaly in result.anomalies:
            sev = anomaly.severity.value
            severity_counts[sev] = severity_counts.get(sev, 0) + 1
        
        summary = {
            "method": result.method,
            "total_analyzed": result.total_analyzed,
            "anomaly_count": result.anomaly_count,
            "anomaly_rate": round(result.anomaly_count / result.total_analyzed * 100, 2) if result.total_analyzed > 0 else 0,
            "threshold_used": result.threshold_used,
            "severity_breakdown": severity_counts,
            "top_anomalies": [
                {
                    "dimension": a.dimension_value,
                    "value": a.metric_value,
                    "expected": a.expected_value,
                    "deviation": a.deviation,
                    "severity": a.severity.value,
                    "description": a.description
                }
                for a in result.anomalies[:10]
            ],
            "statistics": result.statistics,
            "interpretation": self._interpret_results(result)
        }
        
        return summary
    
    def _interpret_results(self, result: AnomalyResult) -> str:
        """Generate natural language interpretation."""
        rate = result.anomaly_count / result.total_analyzed * 100 if result.total_analyzed > 0 else 0
        
        interpretation = f"Found {result.anomaly_count} anomalies out of {result.total_analyzed} analyzed ({rate:.1f}%). "
        
        if result.anomaly_count == 0:
            interpretation += "No significant deviations detected."
        else:
            # Count severity
            critical = sum(1 for a in result.anomalies if a.severity == AnomalySeverity.CRITICAL)
            high = sum(1 for a in result.anomalies if a.severity == AnomalySeverity.HIGH)
            
            if critical > 0:
                interpretation += f"{critical} critical anomalies require immediate attention. "
            if high > 0:
                interpretation += f"{high} high-severity anomalies should be investigated. "
            
            if result.anomalies:
                top = result.anomalies[0]
                interpretation += f"Most significant: {top.dimension_value} ({top.description})"
        
        return interpretation


def detect_anomalies(
    df: pd.DataFrame,
    dimension_column: str,
    value_column: str,
    method: str = "zscore",
    threshold: Optional[float] = None
) -> Tuple[List[Dict[str, Any]], str]:
    """
    Convenience function to detect anomalies.
    
    Args:
        df: Input DataFrame
        dimension_column: Column with dimension values
        value_column: Column with metric values
        method: Detection method (zscore, iqr, modified_zscore)
        threshold: Detection threshold
        
    Returns:
        Tuple of (anomaly list, interpretation string)
    """
    detector = AnomalyDetector()
    
    if method == "iqr":
        result = detector.detect_iqr(df, dimension_column, value_column, threshold)
    elif method == "modified_zscore":
        result = detector.detect_modified_zscore(df, dimension_column, value_column, threshold or 3.5)
    else:
        result = detector.detect_zscore(df, dimension_column, value_column, threshold)
    
    summary = detector.get_anomaly_summary(result)
    
    return summary['top_anomalies'], summary['interpretation']
