"""
Pareto Analysis Engine
Implements the 80/20 rule for identifying vital few contributors
"""

import pandas as pd
import numpy as np
from typing import Optional, Tuple, List, Dict, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class ParetoResult:
    """Result of Pareto analysis."""
    dimension_name: str
    data: pd.DataFrame
    vital_few: List[str]  # Items contributing to threshold
    trivial_many: List[str]  # Remaining items
    threshold_used: float
    vital_few_count: int
    vital_few_contribution: float
    concentration_ratio: float  # How concentrated the distribution is


class ParetoAnalyzer:
    """
    Pareto Analysis Engine.
    
    Identifies the "vital few" contributors that explain most of the variation
    in a metric, following the 80/20 principle.
    """
    
    def __init__(self, default_threshold: float = 0.8):
        """
        Initialize Pareto analyzer.
        
        Args:
            default_threshold: Default threshold for vital few (e.g., 0.8 for 80%)
        """
        self.default_threshold = default_threshold
    
    def analyze(
        self,
        df: pd.DataFrame,
        dimension_column: str,
        value_column: str,
        threshold: Optional[float] = None,
        ascending: bool = False
    ) -> ParetoResult:
        """
        Perform Pareto analysis on a dataset.
        
        Args:
            df: DataFrame with dimension and value columns
            dimension_column: Column containing dimension values
            value_column: Column containing metric values
            threshold: Cumulative threshold for vital few (default 0.8)
            ascending: If True, analyze from smallest to largest
            
        Returns:
            ParetoResult with analysis details
        """
        threshold = threshold or self.default_threshold
        
        # Create a working copy
        analysis_df = df[[dimension_column, value_column]].copy()
        analysis_df.columns = ['dimension', 'value']
        
        # Handle negative values by taking absolute value for ranking
        has_negatives = (analysis_df['value'] < 0).any()
        if has_negatives:
            analysis_df['abs_value'] = analysis_df['value'].abs()
            sort_column = 'abs_value'
        else:
            sort_column = 'value'
        
        # Sort by value
        analysis_df = analysis_df.sort_values(sort_column, ascending=ascending)
        analysis_df = analysis_df.reset_index(drop=True)
        
        # Calculate total and percentages
        total = analysis_df[sort_column].sum()
        if total == 0:
            logger.warning("Total value is zero, cannot calculate percentages")
            return ParetoResult(
                dimension_name=dimension_column,
                data=analysis_df,
                vital_few=[],
                trivial_many=analysis_df['dimension'].tolist(),
                threshold_used=threshold,
                vital_few_count=0,
                vital_few_contribution=0.0,
                concentration_ratio=0.0
            )
        
        analysis_df['pct_of_total'] = analysis_df[sort_column] / total
        analysis_df['cumulative_pct'] = analysis_df['pct_of_total'].cumsum()
        
        # Calculate rank
        analysis_df['rank'] = range(1, len(analysis_df) + 1)
        
        # Identify vital few (first items to reach threshold)
        vital_few_mask = analysis_df['cumulative_pct'].shift(1, fill_value=0) < threshold
        vital_few_df = analysis_df[vital_few_mask]
        
        vital_few = vital_few_df['dimension'].tolist()
        trivial_many = analysis_df[~analysis_df['dimension'].isin(vital_few)]['dimension'].tolist()
        
        # Calculate concentration ratio (Gini-like measure)
        n = len(analysis_df)
        if n > 1:
            # Proportion of items in vital few
            pct_items = len(vital_few) / n
            # Proportion of value in vital few
            pct_value = vital_few_df[sort_column].sum() / total
            # Concentration = how much value is captured by few items
            concentration_ratio = pct_value / pct_items if pct_items > 0 else 0
        else:
            concentration_ratio = 1.0
        
        # Prepare output dataframe
        output_columns = ['dimension', 'value', 'pct_of_total', 'cumulative_pct', 'rank']
        if has_negatives:
            output_columns.insert(2, 'abs_value')
        
        result_df = analysis_df[output_columns].copy()
        result_df.columns = [dimension_column, value_column, 'pct_of_total', 'cumulative_pct', 'rank']
        if has_negatives:
            result_df.columns = [dimension_column, value_column, 'abs_value', 'pct_of_total', 'cumulative_pct', 'rank']
        
        return ParetoResult(
            dimension_name=dimension_column,
            data=result_df,
            vital_few=vital_few,
            trivial_many=trivial_many,
            threshold_used=threshold,
            vital_few_count=len(vital_few),
            vital_few_contribution=vital_few_df[sort_column].sum() / total if total > 0 else 0,
            concentration_ratio=concentration_ratio
        )
    
    def analyze_change(
        self,
        df: pd.DataFrame,
        dimension_column: str,
        baseline_column: str,
        comparison_column: str,
        threshold: Optional[float] = None
    ) -> ParetoResult:
        """
        Perform Pareto analysis on the change between two periods.
        
        Identifies which dimension values contributed most to the total change.
        
        Args:
            df: DataFrame with dimension and period columns
            dimension_column: Column containing dimension values
            baseline_column: Column with baseline period values
            comparison_column: Column with comparison period values
            threshold: Cumulative threshold for vital few
            
        Returns:
            ParetoResult for the change analysis
        """
        # Calculate change
        analysis_df = df[[dimension_column, baseline_column, comparison_column]].copy()
        analysis_df['change'] = analysis_df[comparison_column] - analysis_df[baseline_column]
        
        # For contribution analysis, we care about direction-aligned changes
        total_change = analysis_df['change'].sum()
        
        if total_change < 0:
            # If overall change is negative, we want to find what drove the decline
            # Sort by most negative first
            return self.analyze(
                analysis_df,
                dimension_column,
                'change',
                threshold,
                ascending=True  # Most negative first
            )
        else:
            # If overall change is positive, sort by most positive first
            return self.analyze(
                analysis_df,
                dimension_column,
                'change',
                threshold,
                ascending=False  # Most positive first
            )
    
    def get_pareto_summary(self, result: ParetoResult) -> Dict[str, Any]:
        """
        Generate a summary of Pareto analysis results.
        
        Args:
            result: ParetoResult from analysis
            
        Returns:
            Dictionary with summary statistics and insights
        """
        n_items = len(result.data)
        vital_few_pct = (result.vital_few_count / n_items * 100) if n_items > 0 else 0
        
        summary = {
            "dimension": result.dimension_name,
            "total_items": n_items,
            "vital_few_count": result.vital_few_count,
            "vital_few_percentage": round(vital_few_pct, 1),
            "vital_few_contribution": round(result.vital_few_contribution * 100, 1),
            "threshold_used": round(result.threshold_used * 100, 1),
            "concentration_ratio": round(result.concentration_ratio, 2),
            "vital_few_items": result.vital_few[:10],  # Top 10
            "follows_pareto": vital_few_pct <= 30 and result.vital_few_contribution >= 0.7,
            "interpretation": self._interpret_results(result)
        }
        
        return summary
    
    def _interpret_results(self, result: ParetoResult) -> str:
        """Generate natural language interpretation of results."""
        n_items = len(result.data)
        vital_few_pct = (result.vital_few_count / n_items * 100) if n_items > 0 else 0
        contribution_pct = result.vital_few_contribution * 100
        
        if result.vital_few_count == 0:
            return "Unable to identify significant contributors."
        
        interpretation = (
            f"{result.vital_few_count} out of {n_items} {result.dimension_name} values "
            f"({vital_few_pct:.0f}%) account for {contribution_pct:.0f}% of the total. "
        )
        
        if result.concentration_ratio > 3:
            interpretation += "This shows high concentration - a few items dominate. "
        elif result.concentration_ratio > 1.5:
            interpretation += "This shows moderate concentration. "
        else:
            interpretation += "The distribution is relatively even. "
        
        if result.vital_few:
            top_items = result.vital_few[:3]
            interpretation += f"Top contributors: {', '.join(str(x) for x in top_items)}."
        
        return interpretation


def run_pareto_analysis(
    df: pd.DataFrame,
    dimension_column: str,
    value_column: str,
    threshold: float = 0.8
) -> Tuple[pd.DataFrame, List[str], str]:
    """
    Convenience function to run Pareto analysis.
    
    Args:
        df: Input DataFrame
        dimension_column: Column to analyze
        value_column: Metric column
        threshold: Cumulative threshold
        
    Returns:
        Tuple of (result DataFrame, vital few list, interpretation string)
    """
    analyzer = ParetoAnalyzer(default_threshold=threshold)
    result = analyzer.analyze(df, dimension_column, value_column)
    summary = analyzer.get_pareto_summary(result)
    
    return result.data, result.vital_few, summary['interpretation']
