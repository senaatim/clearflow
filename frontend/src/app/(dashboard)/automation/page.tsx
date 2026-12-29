'use client';

import { useState, useEffect, useCallback } from 'react';
import {
  Play,
  Pause,
  Plus,
  TrendingUp,
  DollarSign,
  AlertTriangle,
  Clock,
  Trash2,
  X,
} from 'lucide-react';
import { Header, Button } from '@/components/layout/header';
import { Card, CardHeader } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { StatCard } from '@/components/ui/stat-card';
import { automationApi, portfolioApi, transactionApi, handleApiError } from '@/lib/api-client';
import { formatCurrency } from '@/lib/utils';
import type { AutomationRule } from '@/types';

interface LedgerActivityItem {
  id: string;
  symbol?: string;
  type: string;
  quantity?: number;
  totalAmount?: number;
  createdAt: string;
}

const ruleIconMap: Record<string, React.ElementType> = {
  rebalance: TrendingUp,
  contribution: DollarSign,
  alert: AlertTriangle,
};

export default function AutomationPage() {
  const [rules, setRules] = useState<AutomationRule[]>([]);
  const [recentActivity, setRecentActivity] = useState<LedgerActivityItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Create Rule Modal state
  const [createOpen, setCreateOpen] = useState(false);
  const [ruleName, setRuleName] = useState('');
  const [ruleType, setRuleType] = useState<'alert' | 'rebalance' | 'contribution'>('alert');
  const [targetSymbol, setTargetSymbol] = useState('DANGCEM');
  const [thresholdValue, setThresholdValue] = useState('5');
  const [creating, setCreating] = useState(false);

  // Quick Settings state
  const [autoRebalance, setAutoRebalance] = useState(true);
  const [dividendReinvestment, setDividendReinvestment] = useState(false);
  const [taxLossAlerts, setTaxLossAlerts] = useState(true);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const [rulesRes, portfoliosRes] = await Promise.all([
        automationApi.listRules(),
        portfolioApi.list().catch(() => ({ data: [] })),
      ]);

      const rulesData = rulesRes.data;
      const rawRules = Array.isArray(rulesData) ? rulesData : rulesData?.data ?? [];
      const normalizedRules: AutomationRule[] = rawRules.map((r: any) => ({
        id: String(r.id),
        name: String(r.name ?? 'Unnamed Rule'),
        type: String(r.type ?? 'alert') as AutomationRule['type'],
        isActive: Boolean(r.isActive ?? r.is_active ?? true),
        lastTriggered: r.lastTriggered ?? r.last_triggered ?? undefined,
        createdAt: String(r.createdAt ?? r.created_at ?? new Date().toISOString()),
        conditions: r.conditions ?? {},
        actions: r.actions ?? {},
      }));
      setRules(normalizedRules);

      const pList = Array.isArray(portfoliosRes.data)
        ? portfoliosRes.data
        : portfoliosRes.data?.data ?? portfoliosRes.data?.portfolios ?? [];

      const txItems: LedgerActivityItem[] = [];
      for (const p of pList.slice(0, 3)) {
        const pid = p.id ?? p._id;
        if (!pid) continue;
        try {
          const txRes = await transactionApi.list(String(pid), { limit: 5 });
          const rawTxs = Array.isArray(txRes.data)
            ? txRes.data
            : txRes.data?.transactions ?? txRes.data?.data ?? [];
          for (const tx of rawTxs) {
            txItems.push({
              id: String(tx.id ?? tx._id ?? Math.random()),
              symbol: tx.symbol ? String(tx.symbol).toUpperCase() : undefined,
              type: String(tx.type ?? 'activity'),
              quantity: tx.quantity != null ? Number(tx.quantity) : undefined,
              totalAmount:
                tx.totalAmount != null || tx.total_amount != null
                  ? Number(tx.totalAmount ?? tx.total_amount)
                  : undefined,
              createdAt: String(
                tx.executedAt ?? tx.executed_at ?? tx.createdAt ?? tx.created_at ?? new Date().toISOString()
              ),
            });
          }
        } catch {
          // ignore individual portfolio transaction errors
        }
      }

      txItems.sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime());
      setRecentActivity(txItems.slice(0, 5));
    } catch (err) {
      setErrorMsg(handleApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleCreateRule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ruleName.trim()) {
      setErrorMsg('Please enter a rule name.');
      return;
    }
    setCreating(true);
    setErrorMsg(null);
    try {
      const numericThreshold = Number(thresholdValue);
      await automationApi.createRule({
        name: ruleName.trim(),
        type: ruleType,
        conditions: {
          symbol: targetSymbol.trim().toUpperCase() || undefined,
          threshold: Number.isFinite(numericThreshold) ? numericThreshold : 0,
        },
        actions: {
          notify: true,
        },
      });
      setRuleName('');
      setCreateOpen(false);
      await loadAll();
    } catch (err) {
      setErrorMsg(handleApiError(err));
    } finally {
      setCreating(false);
    }
  };

  const toggleRule = async (id: string, currentActive: boolean) => {
    setErrorMsg(null);
    try {
      await automationApi.toggleRule(id, !currentActive);
      setRules((prev) =>
        prev.map((rule) => (rule.id === id ? { ...rule, isActive: !currentActive } : rule))
      );
    } catch (err) {
      setErrorMsg(handleApiError(err));
    }
  };

  const handleDeleteRule = async (id: string) => {
    setErrorMsg(null);
    try {
      await automationApi.deleteRule(id);
      setRules((prev) => prev.filter((rule) => rule.id !== id));
    } catch (err) {
      setErrorMsg(handleApiError(err));
    }
  };

  const activeRulesCount = rules.filter((r) => r.isActive).length;
  const pausedRulesCount = rules.length - activeRulesCount;
  const now = new Date();
  const thisMonthActivity = recentActivity.filter((item) => {
    const created = new Date(item.createdAt);
    return (
      !Number.isNaN(created.getTime()) &&
      created.getMonth() === now.getMonth() &&
      created.getFullYear() === now.getFullYear()
    );
  });

  return (
    <>
      <Header
        title="Robo-Advisor Automation"
        subtitle="Configure NGX portfolio alerts, drift checks, and automated preferences"
        actions={
          <Button variant="primary" onClick={() => setCreateOpen(true)}>
            <Plus className="w-4 h-4" />
            Create Rule
          </Button>
        }
      />

      {errorMsg && (
        <div className="mb-6 p-4 rounded-xl bg-accent-danger/15 border border-accent-danger/40 text-sm text-accent-danger">
          {errorMsg}
        </div>
      )}

      {/* Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
        <StatCard
          label="Active Rules"
          value={loading ? '—' : `${activeRulesCount}/${rules.length}`}
          change="Running"
          changeType="positive"
          subtitle="Automation enabled"
          delay={0.1}
        />
        <StatCard
          label="Paused Rules"
          value={loading ? '—' : String(pausedRulesCount)}
          change="Standby"
          changeType="neutral"
          subtitle="Temporarily off"
          delay={0.2}
        />
        <StatCard
          label="Ledger Events (MTD)"
          value={loading ? '—' : String(thisMonthActivity.length)}
          change="NGN"
          changeType="positive"
          subtitle="Recent portfolio activity"
          delay={0.3}
        />
        <StatCard
          label="Monitored Rules"
          value={loading ? '—' : String(rules.length)}
          change="Total"
          changeType="neutral"
          subtitle="Configured strategies"
          delay={0.4}
        />
      </div>

      {/* Automation Rules & Recent Portfolio Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        <Card className="animate-fade-in-up" style={{ animationDelay: '0.5s' }}>
          <CardHeader title="Automation Rules" />
          <div className="space-y-4">
            {loading ? (
              <div className="text-sm text-text-muted text-center py-6">Loading rules...</div>
            ) : rules.length === 0 ? (
              <div className="text-sm text-text-muted text-center py-6">
                No automation rules yet. Click &ldquo;Create Rule&rdquo; to add one.
              </div>
            ) : (
              rules.map((rule) => {
                const Icon = ruleIconMap[rule.type] ?? TrendingUp;
                const cond = (rule.conditions ?? {}) as { symbol?: string; threshold?: number };
                return (
                  <div
                    key={rule.id}
                    className={`p-4 bg-background-tertiary rounded-xl border-l-4 ${
                      rule.isActive ? 'border-accent-primary' : 'border-text-muted'
                    }`}
                  >
                    <div className="flex items-start gap-4">
                      <div
                        className={`w-10 h-10 rounded-xl flex items-center justify-center ${
                          rule.isActive
                            ? 'bg-accent-primary/20 text-accent-primary'
                            : 'bg-background-secondary text-text-muted'
                        }`}
                      >
                        <Icon className="w-5 h-5" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-1 flex-wrap">
                          <h4 className="font-semibold truncate">{rule.name}</h4>
                          <Badge variant={rule.isActive ? 'positive' : 'neutral'}>
                            {rule.isActive ? 'Active' : 'Paused'}
                          </Badge>
                        </div>
                        <p className="text-sm text-text-secondary mb-1 capitalize">
                          {rule.type}
                          {cond.symbol ? ` · ${cond.symbol}` : ''}
                          {cond.threshold != null ? ` (${cond.threshold}%)` : ''}
                        </p>
                        {rule.lastTriggered && (
                          <div className="flex items-center gap-1 text-xs text-text-muted">
                            <Clock className="w-3 h-3" />
                            Last triggered: {new Date(rule.lastTriggered).toLocaleDateString()}
                          </div>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => toggleRule(rule.id, rule.isActive)}
                          className={`w-10 h-10 rounded-lg flex items-center justify-center transition-colors ${
                            rule.isActive
                              ? 'bg-accent-primary/20 text-accent-primary hover:bg-accent-primary/30'
                              : 'bg-background-secondary text-text-muted hover:bg-background-primary'
                          }`}
                          title={rule.isActive ? 'Pause rule' : 'Activate rule'}
                        >
                          {rule.isActive ? (
                            <Pause className="w-5 h-5" />
                          ) : (
                            <Play className="w-5 h-5" />
                          )}
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteRule(rule.id)}
                          className="w-10 h-10 rounded-lg flex items-center justify-center text-text-muted hover:text-accent-danger hover:bg-background-secondary transition-colors"
                          title="Delete rule"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </Card>

        {/* Recent Portfolio Ledger Activity */}
        <Card className="animate-fade-in-up" style={{ animationDelay: '0.6s' }}>
          <CardHeader title="Recent Portfolio Activity" />
          <div className="space-y-4">
            {loading ? (
              <div className="text-sm text-text-muted text-center py-6">Loading activity...</div>
            ) : recentActivity.length === 0 ? (
              <div className="text-sm text-text-muted text-center py-6">No recent activity</div>
            ) : (
              recentActivity.map((item) => (
                <div key={item.id} className="p-4 bg-background-tertiary rounded-xl">
                  <div className="flex items-start justify-between mb-1">
                    <div>
                      <div className="flex items-center gap-2 mb-1">
                        <span className="font-semibold font-mono">{item.symbol || 'PORTFOLIO'}</span>
                        <Badge variant="neutral">{item.type.toUpperCase()}</Badge>
                      </div>
                      <p className="text-sm text-text-secondary">
                        {item.quantity != null ? `${item.quantity} shares` : 'Ledger entry'}
                        {item.totalAmount != null ? ` · ${formatCurrency(item.totalAmount)}` : ''}
                      </p>
                    </div>
                  </div>
                  <div className="text-xs text-text-muted font-mono">
                    {new Date(item.createdAt).toLocaleString()}
                  </div>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>

      {/* Quick Settings */}
      <Card className="animate-fade-in-up" style={{ animationDelay: '0.7s' }}>
        <CardHeader title="Quick Settings" />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="p-4 bg-background-tertiary rounded-xl">
            <div className="flex items-center justify-between mb-4">
              <span className="font-medium">Auto-Rebalancing</span>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={autoRebalance}
                  onChange={(e) => setAutoRebalance(e.target.checked)}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-background-primary peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-text-primary after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-accent-primary" />
              </label>
            </div>
            <p className="text-sm text-text-secondary">
              Flag portfolio allocation drift against target weights
            </p>
          </div>

          <div className="p-4 bg-background-tertiary rounded-xl">
            <div className="flex items-center justify-between mb-4">
              <span className="font-medium">Dividend Reinvestment</span>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={dividendReinvestment}
                  onChange={(e) => setDividendReinvestment(e.target.checked)}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-background-primary peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-text-primary after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-accent-primary" />
              </label>
            </div>
            <p className="text-sm text-text-secondary">
              Track dividend payouts for reinvestment planning
            </p>
          </div>

          <div className="p-4 bg-background-tertiary rounded-xl">
            <div className="flex items-center justify-between mb-4">
              <span className="font-medium">Tax-Loss Alerts</span>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={taxLossAlerts}
                  onChange={(e) => setTaxLossAlerts(e.target.checked)}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-background-primary peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-text-primary after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-accent-primary" />
              </label>
            </div>
            <p className="text-sm text-text-secondary">
              Get notified of tax-loss harvesting opportunities
            </p>
          </div>
        </div>
      </Card>

      {/* Create Rule Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="w-full max-w-md rounded-2xl border border-border bg-background-secondary p-6 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold">Create Automation Rule</h2>
              <button
                type="button"
                onClick={() => setCreateOpen(false)}
                className="p-1.5 rounded-lg hover:bg-background-tertiary text-text-muted"
                aria-label="Close modal"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleCreateRule} className="space-y-4">
              <div>
                <label className="block text-xs text-text-muted mb-1">Rule Name</label>
                <input
                  type="text"
                  value={ruleName}
                  onChange={(e) => setRuleName(e.target.value)}
                  placeholder="DANGCEM Drift Alert"
                  required
                  className="w-full rounded-lg border border-border bg-background-primary px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="block text-xs text-text-muted mb-1">Rule Type</label>
                <select
                  value={ruleType}
                  onChange={(e) =>
                    setRuleType(e.target.value as 'alert' | 'rebalance' | 'contribution')
                  }
                  className="w-full rounded-lg border border-border bg-background-primary px-3 py-2 text-sm"
                >
                  <option value="alert">Alert</option>
                  <option value="rebalance">Rebalance</option>
                  <option value="contribution">Contribution</option>
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-text-muted mb-1">NGX Symbol (Optional)</label>
                  <input
                    type="text"
                    value={targetSymbol}
                    onChange={(e) => setTargetSymbol(e.target.value)}
                    placeholder="DANGCEM"
                    className="w-full rounded-lg border border-border bg-background-primary px-3 py-2 text-sm font-mono uppercase"
                  />
                </div>
                <div>
                  <label className="block text-xs text-text-muted mb-1">Threshold (%)</label>
                  <input
                    type="number"
                    step="any"
                    value={thresholdValue}
                    onChange={(e) => setThresholdValue(e.target.value)}
                    className="w-full rounded-lg border border-border bg-background-primary px-3 py-2 text-sm font-mono"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="secondary" onClick={() => setCreateOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" variant="primary" disabled={creating}>
                  {creating ? 'Saving...' : 'Save Rule'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}