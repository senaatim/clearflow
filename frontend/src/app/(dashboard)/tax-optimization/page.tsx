'use client';

import { useState, useEffect } from 'react';
import { Calculator, TrendingDown, Calendar, Plus, Trash2, X } from 'lucide-react';
import { Header, Button } from '@/components/layout/header';
import { Card, CardHeader } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { StatCard } from '@/components/ui/stat-card';
import { formatCurrency } from '@/lib/utils';
import { taxApi } from '@/lib/api-client';
import { UpgradeGate } from '@/components/ui/upgrade-gate';
import type { TaxSummary, TaxHarvestingOpportunity } from '@/types';

interface GainLossEvent {
  id?: string;
  date: string;
  symbol: string;
  type: string;
  gainLoss: number;
  term: string;
}

interface CalcRow {
  symbol: string;
  proceeds: string;
  costBasis: string;
  term: 'short' | 'long';
}

interface CalcResult {
  currency: string;
  total_gain_loss: number;
  short_term_gain_loss: number;
  long_term_gain_loss: number;
  estimated_tax_impact: number;
  effective_tax_rate: number;
  recommendations: string[];
}

function formatApiError(err: unknown, fallback: string): string {
  const anyErr = err as {
    message?: string;
    response?: { data?: { detail?: unknown; message?: string } };
  };
  const detail = anyErr?.response?.data?.detail;

  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (typeof item === 'string') return item;
        if (item && typeof item === 'object') {
          const obj = item as { loc?: unknown[]; msg?: string };
          const field = Array.isArray(obj.loc) ? obj.loc.slice(1).join('.') : '';
          return field ? `${field}: ${obj.msg ?? 'Invalid value'}` : (obj.msg ?? 'Invalid input');
        }
        return String(item);
      })
      .filter(Boolean);

    if (messages.length > 0) {
      return messages.join(' | ');
    }
  }

  if (detail && typeof detail === 'object' && 'msg' in detail) {
    return String((detail as { msg?: unknown }).msg ?? fallback);
  }

  if (typeof anyErr?.response?.data?.message === 'string') {
    return anyErr.response.data.message;
  }

  return typeof anyErr?.message === 'string' && anyErr.message ? anyErr.message : fallback;
}

export default function TaxOptimizationPage() {
  const [taxSummary, setTaxSummary] = useState<TaxSummary | null>(null);
  const [harvestingOpportunities, setHarvestingOpportunities] = useState<TaxHarvestingOpportunity[]>([]);
  const [recentTransactions, setRecentTransactions] = useState<GainLossEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [forbidden, setForbidden] = useState(false);

  // Interactive Tax Impact Calculator Modal state
  const [calcOpen, setCalcOpen] = useState(false);
  const [calcRows, setCalcRows] = useState<CalcRow[]>([
    { symbol: 'DANGCEM', proceeds: '1500000', costBasis: '1150000', term: 'short' },
  ]);
  const [calcResult, setCalcResult] = useState<CalcResult | null>(null);
  const [calcLoading, setCalcLoading] = useState(false);
  const [calcError, setCalcError] = useState<string | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      setLoading(true);
      try {
        const [summaryRes, harvestRes, gainsRes] = await Promise.all([
          taxApi.getSummary(),
          taxApi.getHarvestingOpportunities(),
          taxApi.getGainsLosses(),
        ]);

        const rawSummary = (summaryRes.data ?? {}) as Record<string, unknown>;
        setTaxSummary({
          currency: String(rawSummary.currency ?? 'NGN'),
          year: Number(rawSummary.year ?? new Date().getFullYear()),
          totalRealizedGains: Number(
            rawSummary.totalRealizedGains ?? rawSummary.total_realized_gains ?? 0
          ),
          totalRealizedLosses: Number(
            rawSummary.totalRealizedLosses ?? rawSummary.total_realized_losses ?? 0
          ),
          netGainLoss: Number(rawSummary.netGainLoss ?? rawSummary.net_gain_loss ?? 0),
          shortTermGains: Number(
            rawSummary.shortTermGains ?? rawSummary.short_term_gains ?? 0
          ),
          longTermGains: Number(rawSummary.longTermGains ?? rawSummary.long_term_gains ?? 0),
          estimatedTaxLiability: Number(
            rawSummary.estimatedTaxLiability ?? rawSummary.estimated_tax_liability ?? 0
          ),
        } as TaxSummary);

        const harvest = harvestRes.data;
        setHarvestingOpportunities(Array.isArray(harvest) ? harvest : harvest?.data ?? []);

        const gains = gainsRes.data;
        const rawRows = Array.isArray(gains)
          ? gains
          : gains?.transactions ?? gains?.data ?? [];

        const normalizedRows: GainLossEvent[] = rawRows.map(
          (row: Record<string, unknown>, idx: number) => ({
            id: typeof row.id === 'string' ? row.id : `tx-${idx}`,
            date: String(row.date ?? ''),
            symbol: String(row.symbol ?? 'UNKNOWN'),
            type: String(row.type ?? 'sell'),
            gainLoss: Number(row.gainLoss ?? row.gain_loss ?? 0),
            term: String(row.term ?? 'short').toLowerCase(),
          })
        );
        setRecentTransactions(normalizedRows);
      } catch (err: unknown) {
        const status = (err as { response?: { status?: number } })?.response?.status;
        if (status === 403) setForbidden(true);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  const totalPotentialSavings = harvestingOpportunities.reduce((sum, o) => {
    const item = o as unknown as Record<string, unknown>;
    return sum + Number(item.potentialTaxSavings ?? item.potential_tax_savings ?? 0);
  }, 0);

  const openCalculator = () => {
    setCalcError(null);
    setCalcResult(null);
    setCalcOpen(true);
  };

  const addCalcRow = () => {
    setCalcRows((prev) => [
      ...prev,
      { symbol: 'GTCO', proceeds: '0', costBasis: '0', term: 'short' },
    ]);
  };

  const removeCalcRow = (index: number) => {
    setCalcRows((prev) => (prev.length > 1 ? prev.filter((_, i) => i !== index) : prev));
  };

  const updateCalcRow = (index: number, field: keyof CalcRow, value: string) => {
    setCalcRows((prev) =>
      prev.map((row, i) => (i === index ? { ...row, [field]: value } : row))
    );
  };

  const handleCalculateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setCalcLoading(true);
    setCalcError(null);

    try {
      const payload = calcRows.map((row) => {
        const parsedProceeds = Number(row.proceeds);
        const parsedCostBasis = Number(row.costBasis);
        return {
          symbol: (row.symbol || 'NGX').trim().toUpperCase(),
          proceeds: Number.isFinite(parsedProceeds) ? parsedProceeds : 0,
          cost_basis: Number.isFinite(parsedCostBasis) ? parsedCostBasis : 0,
          term: row.term,
        };
      });

      const res = await taxApi.calculateImpact(payload);
      const raw = (res.data ?? {}) as Record<string, unknown>;

      setCalcResult({
        currency: String(raw.currency ?? 'NGN'),
        total_gain_loss: Number(raw.total_gain_loss ?? raw.totalGainLoss ?? 0),
        short_term_gain_loss: Number(raw.short_term_gain_loss ?? raw.shortTermGainLoss ?? 0),
        long_term_gain_loss: Number(raw.long_term_gain_loss ?? raw.longTermGainLoss ?? 0),
        estimated_tax_impact: Number(raw.estimated_tax_impact ?? raw.estimatedTaxImpact ?? 0),
        effective_tax_rate: Number(raw.effective_tax_rate ?? raw.effectiveTaxRate ?? 0),
        recommendations: Array.isArray(raw.recommendations)
          ? raw.recommendations.map((r) => String(r))
          : [],
      });
    } catch (err: unknown) {
      setCalcError(formatApiError(err, 'Failed to calculate tax impact'));
    } finally {
      setCalcLoading(false);
    }
  };

  if (forbidden) {
    return (
      <>
        <Header
          title="Tax Optimization"
          subtitle="Review realized disposals and potential tax-loss harvesting opportunities"
        />
        <UpgradeGate
          requiredTier="premium"
          featureName="Tax Optimization"
          description="Unlock tax-loss harvesting, gain/loss tracking, and smart tax strategies with ClearFlow Premium."
        />
      </>
    );
  }

  return (
    <>
      <Header
        title="Tax Optimization"
        subtitle="Review realized disposals and potential tax-loss harvesting opportunities"
        actions={
          <Button variant="primary" onClick={openCalculator}>
            <Calculator className="w-4 h-4" />
            Calculate Impact
          </Button>
        }
      />

      {/* Tax Summary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-6 mb-6 md:mb-8">
        <StatCard
          label="Estimated Tax Liability"
          value={loading ? '—' : taxSummary ? formatCurrency(taxSummary.estimatedTaxLiability) : 'N/A'}
          change={taxSummary ? String(taxSummary.year) : '—'}
          changeType="neutral"
          subtitle="Illustrative estimate"
          delay={0.1}
        />
        <StatCard
          label="Net Realized Gains"
          value={loading ? '—' : taxSummary ? formatCurrency(taxSummary.netGainLoss) : 'N/A'}
          change={taxSummary ? `+${formatCurrency(taxSummary.totalRealizedGains)}` : '—'}
          changeType="positive"
          subtitle="YTD total"
          delay={0.2}
        />
        <StatCard
          label="Tax-Loss Harvesting"
          value={loading ? '—' : formatCurrency(totalPotentialSavings)}
          change="Available"
          changeType="positive"
          subtitle="Estimated savings"
          delay={0.3}
        />
        <StatCard
          label="Long-Term Gains"
          value={loading ? '—' : taxSummary ? formatCurrency(taxSummary.longTermGains) : 'N/A'}
          change="12m+ held"
          changeType="positive"
          subtitle="Longer holding period"
          delay={0.4}
        />
      </div>

      {/* Tax Breakdown and Harvesting */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 md:gap-6 mb-6 md:mb-8">
        {/* Tax Breakdown */}
        <Card className="animate-fade-in-up" style={{ animationDelay: '0.5s' }}>
          <CardHeader title={taxSummary ? `${taxSummary.year} Tax Summary` : 'Tax Summary'} />
          {loading ? (
            <div className="text-sm text-text-muted text-center py-10">Loading tax data...</div>
          ) : !taxSummary ? (
            <div className="text-sm text-text-muted text-center py-10">No tax data available</div>
          ) : (
            <div className="space-y-4 md:space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3 md:p-4 bg-background-tertiary rounded-xl">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 md:w-10 md:h-10 bg-success/20 rounded-lg flex items-center justify-center flex-shrink-0">
                    <TrendingDown className="w-4 h-4 md:w-5 md:h-5 text-success transform rotate-180" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-xs md:text-sm text-text-muted">Short-Term Gains</div>
                    <div className="font-semibold text-sm md:text-base">Held under 12 months</div>
                  </div>
                </div>
                <div className="text-left sm:text-right ml-11 sm:ml-0">
                  <div className="text-lg md:text-xl font-bold font-mono">
                    {formatCurrency(taxSummary.shortTermGains)}
                  </div>
                </div>
              </div>

              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3 md:p-4 bg-background-tertiary rounded-xl">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 md:w-10 md:h-10 bg-accent-primary/20 rounded-lg flex items-center justify-center flex-shrink-0">
                    <Calendar className="w-4 h-4 md:w-5 md:h-5 text-accent-primary" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-xs md:text-sm text-text-muted">Long-Term Gains</div>
                    <div className="font-semibold text-sm md:text-base">Held 12+ months</div>
                  </div>
                </div>
                <div className="text-left sm:text-right ml-11 sm:ml-0">
                  <div className="text-lg md:text-xl font-bold font-mono">
                    {formatCurrency(taxSummary.longTermGains)}
                  </div>
                </div>
              </div>

              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3 md:p-4 bg-background-tertiary rounded-xl">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 md:w-10 md:h-10 bg-accent-danger/20 rounded-lg flex items-center justify-center flex-shrink-0">
                    <TrendingDown className="w-4 h-4 md:w-5 md:h-5 text-accent-danger" />
                  </div>
                  <div className="min-w-0">
                    <div className="text-xs md:text-sm text-text-muted">Realized Losses</div>
                    <div className="font-semibold text-sm md:text-base">Realized disposal losses</div>
                  </div>
                </div>
                <div className="text-left sm:text-right ml-11 sm:ml-0">
                  <div className="text-lg md:text-xl font-bold font-mono text-accent-danger">
                    {formatCurrency(taxSummary.totalRealizedLosses)}
                  </div>
                </div>
              </div>

              <div className="border-t border-border pt-4">
                <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2">
                  <span className="text-base md:text-lg font-semibold">Estimated Tax Liability</span>
                  <span className="text-xl md:text-2xl font-bold font-mono">
                    {formatCurrency(taxSummary.estimatedTaxLiability)}
                  </span>
                </div>
              </div>
            </div>
          )}
        </Card>

        {/* Tax-Loss Harvesting */}
        <Card className="animate-fade-in-up" style={{ animationDelay: '0.6s' }}>
          <CardHeader title="Tax-Loss Harvesting Opportunities" />
          {loading ? (
            <div className="text-sm text-text-muted text-center py-10">Loading opportunities...</div>
          ) : harvestingOpportunities.length === 0 ? (
            <div className="text-sm text-text-muted text-center py-10">No harvesting opportunities found</div>
          ) : (
            <div className="space-y-3 md:space-y-4">
              {harvestingOpportunities.map((opp, idx) => {
                const item = opp as unknown as Record<string, unknown>;
                const assetId = String(item.assetId ?? item.asset_id ?? `opp-${idx}`);
                const symbol = String(item.symbol ?? '');
                const unrealizedLoss = Number(item.unrealizedLoss ?? item.unrealized_loss ?? 0);
                const potentialSavings = Number(
                  item.potentialTaxSavings ?? item.potential_tax_savings ?? 0
                );
                const replacement =
                  item.suggestedReplacement ?? item.suggested_replacement
                    ? String(item.suggestedReplacement ?? item.suggested_replacement)
                    : null;
                const washSaleRisk = Boolean(item.washSaleRisk ?? item.wash_sale_risk);

                return (
                  <div key={assetId} className="p-3 md:p-4 bg-background-tertiary rounded-xl">
                    <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2 mb-3">
                      <div>
                        <div className="flex items-center gap-2 mb-1 flex-wrap">
                          <span className="font-mono font-semibold">{symbol}</span>
                          {washSaleRisk && <Badge variant="warning">Wash Sale Risk</Badge>}
                        </div>
                      </div>
                      <div className="text-left sm:text-right">
                        <div className="text-xs md:text-sm text-text-muted">Estimated Savings</div>
                        <div className="text-base md:text-lg font-bold text-success font-mono">
                          {formatCurrency(potentialSavings)}
                        </div>
                      </div>
                    </div>
                    <div className="flex flex-col sm:flex-row sm:items-center gap-2 sm:gap-4 text-xs md:text-sm">
                      <div>
                        <span className="text-text-muted">Loss: </span>
                        <span className="font-mono text-accent-danger">
                          -{formatCurrency(unrealizedLoss)}
                        </span>
                      </div>
                      {replacement && (
                        <div className="flex items-center gap-1">
                          <span className="text-text-muted">Peer alternative:</span>
                          <span className="font-mono text-accent-primary">{replacement}</span>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Card>
      </div>

      {/* Recent Taxable Events */}
      <Card className="animate-fade-in-up" style={{ animationDelay: '0.7s' }}>
        <CardHeader title="Recent Taxable Events" />
        {loading ? (
          <div className="text-sm text-text-muted text-center py-6">Loading transactions...</div>
        ) : recentTransactions.length === 0 ? (
          <div className="text-sm text-text-muted text-center py-6">No taxable events recorded</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b border-border">
                  <th className="text-left py-4 px-4 text-sm font-medium text-text-muted">Date</th>
                  <th className="text-left py-4 px-4 text-sm font-medium text-text-muted">Symbol</th>
                  <th className="text-left py-4 px-4 text-sm font-medium text-text-muted">Type</th>
                  <th className="text-left py-4 px-4 text-sm font-medium text-text-muted">Term</th>
                  <th className="text-right py-4 px-4 text-sm font-medium text-text-muted">Gain/Loss</th>
                </tr>
              </thead>
              <tbody>
                {recentTransactions.map((tx, i) => {
                  const isLong = tx.term === 'long';
                  return (
                    <tr
                      key={tx.id || i}
                      className="border-b border-border/50 hover:bg-background-tertiary transition-colors"
                    >
                      <td className="py-4 px-4 font-mono text-sm">{tx.date}</td>
                      <td className="py-4 px-4 font-mono font-semibold">{tx.symbol}</td>
                      <td className="py-4 px-4">
                        <Badge variant={tx.type === 'sell' ? 'neutral' : 'positive'}>
                          {tx.type.toUpperCase()}
                        </Badge>
                      </td>
                      <td className="py-4 px-4">
                        <Badge variant={isLong ? 'positive' : 'warning'}>
                          {isLong ? 'Long-Term' : 'Short-Term'}
                        </Badge>
                      </td>
                      <td
                        className={`py-4 px-4 text-right font-mono font-semibold ${
                          tx.gainLoss >= 0 ? 'text-success' : 'text-accent-danger'
                        }`}
                      >
                        {tx.gainLoss >= 0 ? '+' : ''}
                        {formatCurrency(tx.gainLoss)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Tax Impact Calculator Modal */}
      {calcOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="w-full max-w-2xl rounded-2xl border border-border bg-background-secondary p-6 shadow-xl max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-lg font-semibold">Calculate Tax Impact (NGN)</h2>
                <p className="text-xs text-text-muted">
                  Simulate disposal proceeds vs. cost basis to estimate tax liability
                </p>
              </div>
              <button
                type="button"
                onClick={() => setCalcOpen(false)}
                className="p-1.5 rounded-lg hover:bg-background-tertiary text-text-muted"
                aria-label="Close modal"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleCalculateSubmit} className="space-y-4">
              <div className="space-y-3">
                {calcRows.map((row, idx) => (
                  <div
                    key={idx}
                    className="grid grid-cols-1 sm:grid-cols-12 gap-2 p-3 rounded-xl bg-background-tertiary items-end"
                  >
                    <div className="sm:col-span-3">
                      <label className="block text-xs text-text-muted mb-1">Symbol</label>
                      <input
                        type="text"
                        value={row.symbol}
                        onChange={(e) => updateCalcRow(idx, 'symbol', e.target.value)}
                        placeholder="DANGCEM"
                        className="w-full rounded-lg border border-border bg-background-primary px-2.5 py-1.5 text-sm font-mono uppercase"
                      />
                    </div>
                    <div className="sm:col-span-3">
                      <label className="block text-xs text-text-muted mb-1">Proceeds (₦)</label>
                      <input
                        type="number"
                        step="any"
                        value={row.proceeds}
                        onChange={(e) => updateCalcRow(idx, 'proceeds', e.target.value)}
                        className="w-full rounded-lg border border-border bg-background-primary px-2.5 py-1.5 text-sm font-mono"
                      />
                    </div>
                    <div className="sm:col-span-3">
                      <label className="block text-xs text-text-muted mb-1">Cost Basis (₦)</label>
                      <input
                        type="number"
                        step="any"
                        value={row.costBasis}
                        onChange={(e) => updateCalcRow(idx, 'costBasis', e.target.value)}
                        className="w-full rounded-lg border border-border bg-background-primary px-2.5 py-1.5 text-sm font-mono"
                      />
                    </div>
                    <div className="sm:col-span-2">
                      <label className="block text-xs text-text-muted mb-1">Term</label>
                      <select
                        value={row.term}
                        onChange={(e) =>
                          updateCalcRow(idx, 'term', e.target.value as 'short' | 'long')
                        }
                        className="w-full rounded-lg border border-border bg-background-primary px-2 py-1.5 text-sm"
                      >
                        <option value="short">Short</option>
                        <option value="long">Long</option>
                      </select>
                    </div>
                    <div className="sm:col-span-1 flex justify-end">
                      <button
                        type="button"
                        onClick={() => removeCalcRow(idx)}
                        disabled={calcRows.length === 1}
                        className="p-1.5 rounded-lg text-text-muted hover:text-accent-danger hover:bg-background-primary disabled:opacity-30"
                        title="Remove row"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <Button type="button" variant="secondary" onClick={addCalcRow}>
                  <Plus className="w-4 h-4" />
                  Add Disposal
                </Button>

                <div className="flex items-center gap-2">
                  <Button type="button" variant="secondary" onClick={() => setCalcOpen(false)}>
                    Close
                  </Button>
                  <Button type="submit" variant="primary" disabled={calcLoading}>
                    {calcLoading ? 'Calculating...' : 'Run Calculation'}
                  </Button>
                </div>
              </div>

              {calcError && (
                <div className="p-3 rounded-xl bg-accent-danger/15 border border-accent-danger/40 text-sm text-accent-danger">
                  {calcError}
                </div>
              )}

              {calcResult && (
                <div className="mt-4 p-4 rounded-xl bg-background-tertiary border border-border space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-text-muted">Net Gain / Loss</span>
                    <span
                      className={`font-mono font-semibold ${
                        calcResult.total_gain_loss >= 0 ? 'text-success' : 'text-accent-danger'
                      }`}
                    >
                      {calcResult.total_gain_loss >= 0 ? '+' : ''}
                      {formatCurrency(calcResult.total_gain_loss)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-text-muted">Estimated Tax Impact</span>
                    <span className="font-mono font-bold text-base">
                      {formatCurrency(calcResult.estimated_tax_impact)} ({calcResult.effective_tax_rate}%)
                    </span>
                  </div>
                  {calcResult.recommendations.length > 0 && (
                    <ul className="list-disc pl-5 text-xs text-text-muted space-y-1 pt-1">
                      {calcResult.recommendations.map((rec, i) => (
                        <li key={i}>{rec}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </form>
          </div>
        </div>
      )}
    </>
  );
}