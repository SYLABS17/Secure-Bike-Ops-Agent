"""
Contribution Analysis Engine
Decomposes metric changes into component contributions
"""

import pandas as pd
import numpy as np
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ContributionType(Enum):
    """Types of contribution effects."""
    VOLUME = "volume"      # Change in number of transactions
    MIX = "mix"            # Change in composition
    RATE = "rate"          # Change in rate/price
    INTERACTION = "interaction"  # Combined effects


@dataclass
class ContributionComponent:
    """A single contribution component."""
    name: str
    type: ContributionType
    absolute_value: float
    percentage_of_total: float
    description: str


@dataclass
class ContributionResult:
    """Result of contribution analysis."""
    total_change: float
    total_change_pct: float
    components: List[ContributionComponent]
    by_dimension: Optional[pd.DataFrame] = None
    unexplained: float = 0.0
    decomposition_quality: float = 1.0  # How well components explain total


class ContributionAnalyzer:
    """
    Contribution Analysis Engine.
    
    Decomposes changes in metrics into:
    - Volume effect: Change due to transaction counts
    - Mix effect: Change due to composition shifts
    - Rate effect: Change due to price/rate changes
    """
    
    def __init__(self):
        pass
    
    def simple_contribution(
        self,
        df: pd.DataFrame,
        dimension_column: str,
        baseline_column: str,
        comparison_column: str
    ) -> pd.DataFrame:
        """
        Calculate simple contribution of each dimension value to total change.
        
        Args:
            df: DataFrame with dimension and period columns
            dimension_column: Column containing dimension values
            baseline_column: Column with baseline values
            comparison_column: Column with comparison values
            
        Returns:
            DataFrame with contribution analysis
        """
        result = df[[dimension_column, baseline_column, comparison_column]].copy()
        
        # Calculate change
        result['change'] = result[comparison_column] - result[baseline_column]
        
        # Calculate total change
        total_change = result['change'].sum()
        
        # Calculate contribution percentage
        if total_change != 0:
            result['contribution_pct'] = (result['change'] / total_change) * 100
        else:
            result['contribution_pct'] = 0
        
        # Calculate cumulative contribution (after sorting by absolute change)
        result = result.sort_values('change', key=abs, ascending=False)
        result['cumulative_contribution_pct'] = result['contribution_pct'].abs().cumsum()
        
        # Calculate percent change for each dimension
        result['pct_change'] = np.where(
            result[baseline_column] != 0,
            (result['change'] / result[baseline_column]) * 100,
            np.where(result['change'] > 0, np.inf, np.where(result['change'] < 0, -np.inf, 0))
        )
        
        return result.reset_index(drop=True)
    
    def waterfall_decomposition(
        self,
        baseline_total: float,
        comparison_total: float,
        df: pd.DataFrame,
        dimension_column: str,
        baseline_column: str,
        comparison_column: str
    ) -> ContributionResult:
        """
        Create waterfall decomposition showing how each dimension contributes.
        
        Args:
            baseline_total: Total value in baseline period
            comparison_total: Total value in comparison period
            df: DataFrame with dimension breakdowns
            dimension_column: Column with dimension values
            baseline_column: Column with baseline values
            comparison_column: Column with comparison values
            
        Returns:
            ContributionResult with waterfall components
        """
        total_change = comparison_total - baseline_total
        total_change_pct = (total_change / baseline_total * 100) if baseline_total != 0 else 0
        
        # Calculate dimension contributions
        contributions = self.simple_contribution(
            df, dimension_column, baseline_column, comparison_column
        )
        
        # Build components
        components = []
        
        # Add starting point
        components.append(ContributionComponent(
            name="Baseline",
            type=ContributionType.VOLUME,
            absolute_value=baseline_total,
            percentage_of_total=100.0,
            description=f"Starting value: {baseline_total:,.0f}"
        ))
        
        # Add each dimension's contribution
        for _, row in contributions.head(10).iterrows():  # Top 10 contributors
            components.append(ContributionComponent(
                name=str(row[dimension_column]),
                type=ContributionType.MIX,  # Simplified - actual would distinguish types
                absolute_value=row['change'],
                percentage_of_total=row['contribution_pct'],
                description=f"{row[dimension_column]}: {row['change']:+,.0f} ({row['contribution_pct']:+.1f}% of change)"
            ))
        
        # Add ending point
        components.append(ContributionComponent(
            name="Comparison",
            type=ContributionType.VOLUME,
            absolute_value=comparison_total,
            percentage_of_total=100.0,
            description=f"Ending value: {comparison_total:,.0f}"
        ))
        
        # Check decomposition quality
        explained = contributions['change'].sum()
        unexplained = total_change - explained
        decomposition_quality = 1 - abs(unexplained / total_change) if total_change != 0 else 1
        
        return ContributionResult(
            total_change=total_change,
            total_change_pct=total_change_pct,
            components=components,
            by_dimension=contributions,
            unexplained=unexplained,
            decomposition_quality=decomposition_quality
        )
    
    def volume_mix_rate_decomposition(
        self,
        df: pd.DataFrame,
        dimension_column: str,
        baseline_volume: str,
        comparison_volume: str,
        baseline_rate: str,
        comparison_rate: str
    ) -> ContributionResult:
        """
        Decompose change into volume, mix, and rate effects.
        
        This is a more sophisticated analysis that separates:
        - Volume effect: Change due to overall transaction count
        - Mix effect: Change due to shift in composition
        - Rate effect: Change due to rate/price changes
        
        Formula: 
        Revenue = Volume × Mix × Rate
        ΔRevenue = Volume Effect + Mix Effect + Rate Effect + Interaction
        
        Args:
            df: DataFrame with dimension breakdowns
            dimension_column: Column with dimension values
            baseline_volume: Column with baseline volumes
            comparison_volume: Column with comparison volumes
            baseline_rate: Column with baseline rates
            comparison_rate: Column with comparison rates
            
        Returns:
            ContributionResult with volume/mix/rate decomposition
        """
        analysis = df[[dimension_column, baseline_volume, comparison_volume, 
                       baseline_rate, comparison_rate]].copy()
        
        # Calculate totals
        total_baseline_volume = analysis[baseline_volume].sum()
        total_comparison_volume = analysis[comparison_volume].sum()
        
        # Calculate baseline and comparison values
        analysis['baseline_value'] = analysis[baseline_volume] * analysis[baseline_rate]
        analysis['comparison_value'] = analysis[comparison_volume] * analysis[comparison_rate]
        
        total_baseline_value = analysis['baseline_value'].sum()
        total_comparison_value = analysis['comparison_value'].sum()
        total_change = total_comparison_value - total_baseline_value
        
        # Calculate mix (share of volume)
        analysis['baseline_mix'] = analysis[baseline_volume] / total_baseline_volume if total_baseline_volume > 0 else 0
        analysis['comparison_mix'] = analysis[comparison_volume] / total_comparison_volume if total_comparison_volume > 0 else 0
        
        # Calculate overall average rates
        avg_baseline_rate = total_baseline_value / total_baseline_volume if total_baseline_volume > 0 else 0
        avg_comparison_rate = total_comparison_value / total_comparison_volume if total_comparison_volume > 0 else 0
        
        # Decomposition
        # Volume effect: Change in total volume × baseline average rate
        volume_effect = (total_comparison_volume - total_baseline_volume) * avg_baseline_rate
        
        # Rate effect: Baseline volume × change in average rate
        rate_effect = total_baseline_volume * (avg_comparison_rate - avg_baseline_rate)
        
        # Interaction effect: Change in volume × change in rate
        interaction_effect = (total_comparison_volume - total_baseline_volume) * (avg_comparison_rate - avg_baseline_rate)
        
        # Mix effect is the residual
        mix_effect = total_change - volume_effect - rate_effect - interaction_effect
        
        # Build components
        components = [
            ContributionComponent(
                name="Volume Effect",
                type=ContributionType.VOLUME,
                absolute_value=volume_effect,
                percentage_of_total=(volume_effect / total_change * 100) if total_change != 0 else 0,
                description=f"Change due to transaction volume: {volume_effect:+,.0f}"
            ),
            ContributionComponent(
                name="Rate Effect",
                type=ContributionType.RATE,
                absolute_value=rate_effect,
                percentage_of_total=(rate_effect / total_change * 100) if total_change != 0 else 0,
                description=f"Change due to price/rate: {rate_effect:+,.0f}"
            ),
            ContributionComponent(
                name="Mix Effect",
                type=ContributionType.MIX,
                absolute_value=mix_effect,
                percentage_of_total=(mix_effect / total_change * 100) if total_change != 0 else 0,
                description=f"Change due to composition shift: {mix_effect:+,.0f}"
            ),
            ContributionComponent(
                name="Interaction Effect",
                type=ContributionType.INTERACTION,
                absolute_value=interaction_effect,
                percentage_of_total=(interaction_effect / total_change * 100) if total_change != 0 else 0,
                description=f"Combined volume × rate effect: {interaction_effect:+,.0f}"
            )
        ]
        
        # Calculate decomposition quality
        explained = volume_effect + rate_effect + mix_effect + interaction_effect
        unexplained = total_change - explained
        decomposition_quality = 1 - abs(unexplained / total_change) if total_change != 0 else 1
        
        return ContributionResult(
            total_change=total_change,
            total_change_pct=(total_change / total_baseline_value * 100) if total_baseline_value != 0 else 0,
            components=components,
            by_dimension=analysis,
            unexplained=unexplained,
            decomposition_quality=decomposition_quality
        )
    
    def get_contribution_summary(self, result: ContributionResult) -> Dict[str, Any]:
        """
        Generate summary of contribution analysis.
        
        Args:
            result: ContributionResult from analysis
            
        Returns:
            Dictionary with summary and insights
        """
        # Sort components by absolute contribution
        sorted_components = sorted(
            [c for c in result.components if c.type != ContributionType.VOLUME or c.name not in ['Baseline', 'Comparison']],
            key=lambda x: abs(x.absolute_value),
            reverse=True
        )
        
        summary = {
            "total_change": result.total_change,
            "total_change_pct": round(result.total_change_pct, 2),
            "decomposition_quality": round(result.decomposition_quality, 3),
            "components": [
                {
                    "name": c.name,
                    "type": c.type.value,
                    "value": round(c.absolute_value, 2),
                    "pct_of_total": round(c.percentage_of_total, 2),
                    "description": c.description
                }
                for c in sorted_components
            ],
            "top_contributors": [c.name for c in sorted_components[:5]],
            "interpretation": self._interpret_results(result, sorted_components)
        }
        
        return summary
    
    def _interpret_results(
        self,
        result: ContributionResult,
        sorted_components: List[ContributionComponent]
    ) -> str:
        """Generate natural language interpretation."""
        direction = "increased" if result.total_change > 0 else "decreased"
        
        interpretation = (
            f"The metric {direction} by {abs(result.total_change):,.0f} "
            f"({abs(result.total_change_pct):.1f}%). "
        )
        
        if sorted_components:
            top = sorted_components[0]
            interpretation += (
                f"The largest contributor was {top.name} "
                f"({abs(top.percentage_of_total):.0f}% of total change). "
            )
        
        if result.decomposition_quality < 0.95:
            interpretation += (
                f"Note: {100*(1-result.decomposition_quality):.1f}% of the change "
                f"is unexplained by this decomposition. "
            )
        
        return interpretation


def run_contribution_analysis(
    df: pd.DataFrame,
    dimension_column: str,
    baseline_column: str,
    comparison_column: str
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Convenience function to run contribution analysis.
    
    Args:
        df: Input DataFrame
        dimension_column: Column with dimension values
        baseline_column: Column with baseline values
        comparison_column: Column with comparison values
        
    Returns:
        Tuple of (contribution DataFrame, summary dict)
    """
    analyzer = ContributionAnalyzer()
    
    contribution_df = analyzer.simple_contribution(
        df, dimension_column, baseline_column, comparison_column
    )
    
    baseline_total = df[baseline_column].sum()
    comparison_total = df[comparison_column].sum()
    
    result = analyzer.waterfall_decomposition(
        baseline_total, comparison_total,
        df, dimension_column, baseline_column, comparison_column
    )
    
    summary = analyzer.get_contribution_summary(result)
    
    return contribution_df, summary
