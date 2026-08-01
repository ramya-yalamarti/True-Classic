(function () {
  'use strict';
  var h = React.createElement;

  function money(value) {
    var number = Number(value || 0);
    return number.toLocaleString('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 });
  }
  function number(value, digits) {
    return Number(value || 0).toLocaleString('en-US', { maximumFractionDigits: digits == null ? 1 : digits });
  }
  function pct(value, digits) {
    return (Number(value || 0) * 100).toFixed(digits == null ? 1 : digits) + '%';
  }
  function cls() {
    return Array.prototype.slice.call(arguments).filter(Boolean).join(' ');
  }
  function riskClass(value) {
    var v = String(value || '').toUpperCase();
    if (v === 'LOW' || v === 'APPROVED' || v === 'HIGH CONFIDENCE') return 'good';
    if (v === 'HIGH' || v === 'REJECTED') return 'bad';
    if (v === 'MEDIUM' || v === 'PENDING') return 'warn';
    return '';
  }

  function Pill(props) {
    return h('span', { className: cls('pill', props.kind || riskClass(props.children)) }, props.children);
  }

  var UTILIZATION_LABELS = {
    CAPPED_EFFICIENT: 'Capped · scale up',
    WASTING_SPEND: 'Wasting spend',
    UNDERSPENDING: 'Underspending',
    HEALTHY: 'Healthy'
  };

  function utilizationPill(row) {
    if (!row || !row.utilization_flag) return null;
    var severity = row.utilization_severity === 'neutral' ? '' : row.utilization_severity;
    return h(Pill, { kind: severity }, UTILIZATION_LABELS[row.utilization_flag] || row.utilization_flag);
  }

  function KpiCard(props) {
    return h('div', { className: 'card' },
      h('div', { className: 'kpi-label' }, props.label),
      h('div', { className: 'kpi-value' }, props.value),
      props.sub ? h('div', { className: 'kpi-sub' }, props.sub) : null
    );
  }

  function MetricRow(props) {
    return h('div', { className: 'metric-row' }, h('span', null, props.label), h('strong', null, props.value));
  }

  function SimpleLineChart(props) {
    var values = props.values || [];
    if (!values.length) return h('div', { className: 'empty' }, 'No chart data yet.');
    var width = 720, height = 230, padX = 42, padY = 25;
    var yValues = values.map(function (d) { return Number(d.y || 0); });
    var y2Values = props.secondValues ? props.secondValues.map(function (d) { return Number(d.y || 0); }) : [];
    var all = yValues.concat(y2Values);
    var minY = Math.min.apply(Math, all), maxY = Math.max.apply(Math, all);
    if (minY === maxY) maxY = minY + 1;
    var x = function (i) { return padX + i * ((width - padX * 2) / Math.max(values.length - 1, 1)); };
    var y = function (v) { return height - padY - ((v - minY) / (maxY - minY)) * (height - padY * 2); };
    var path = values.map(function (d, i) { return (i ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(d.y).toFixed(1); }).join(' ');
    var path2 = props.secondValues ? props.secondValues.map(function (d, i) { return (i ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(d.y).toFixed(1); }).join(' ') : null;
    var area = path + ' L' + x(values.length - 1).toFixed(1) + ',' + (height - padY) + ' L' + x(0).toFixed(1) + ',' + (height - padY) + ' Z';
    var grid = [0, .25, .5, .75, 1].map(function (ratio, i) {
      var yy = padY + ratio * (height - 2 * padY);
      var val = maxY - ratio * (maxY - minY);
      return h('g', { key: i },
        h('line', { className: 'gridline', x1: padX, x2: width - padX, y1: yy, y2: yy }),
        h('text', { x: 2, y: yy + 3 }, props.moneyAxis ? money(val) : number(val, 1))
      );
    });
    var labels = values.map(function (d, i) {
      if (i !== 0 && i !== values.length - 1 && i % Math.ceil(values.length / 5) !== 0) return null;
      return h('text', { key: i, x: x(i), y: height - 5, textAnchor: 'middle' }, d.label || '');
    });
    return h('svg', { className: 'chart', viewBox: '0 0 ' + width + ' ' + height, preserveAspectRatio: 'none' },
      grid,
      h('path', { className: 'area', d: area }),
      h('path', { className: 'line', d: path }),
      path2 ? h('path', { className: 'line2', d: path2 }) : null,
      labels
    );
  }

  function DataTable(props) {
    var columns = props.columns || [];
    var rows = props.rows || [];
    return h('div', { className: 'table-wrap' },
      h('table', null,
        h('thead', null, h('tr', null, columns.map(function (c) { return h('th', { key: c.key }, c.label); }))),
        h('tbody', null, rows.map(function (row, idx) {
          return h('tr', { key: row.id || row.campaign_id || idx }, columns.map(function (c) {
            var value = c.render ? c.render(row[c.key], row) : row[c.key];
            return h('td', { key: c.key }, value == null ? '—' : value);
          }));
        }))
      )
    );
  }

  var NAV = [
    ['overview', 'Overview'],
    ['ingestion', 'Data Ingestion'],
    ['forecast', 'Forecasting'],
    ['optimizer', 'Budget Optimizer'],
    ['approvals', 'Approval Center'],
    ['execution', 'Execution Log']
  ];

  var TITLES = {
    overview: ['Paid Media Command Center', 'Unified performance, efficiency, and inventory signals across Meta and Google.'],
    ingestion: ['Cross-Platform Data Ingestion', 'Normalize mismatched schemas, reconcile SKUs, and surface data-quality problems.'],
    forecast: ['AI Performance Forecasting', 'Leakage-safe XGBoost baseline with fitted, campaign-specific budget-response curves.'],
    optimizer: ['Budget Allocation Optimizer', 'Allocate daily budget using marginal ROAS, acquisition, and inventory constraints.'],
    approvals: ['Marketer Approval Center', 'Review, adjust, approve, or reject every proposed budget change before execution.'],
    execution: ['Execution Log', 'Generate safe, stubbed platform payloads after human approval.']
  };

  function App() {
    React.Component.call(this);
    this.state = {
      tab: 'overview', loading: false, error: null, message: null,
      summary: null, ingestion: null, issues: null, forecast: null, curves: null,
      optimizer: null, recommendations: [], execution: null, aiBriefs: {}, selectedCurveId: null,
      params: { target_roas: 4.0, max_nc_cpa: 55, max_change_pct: 0.25, min_prospecting_share: 0.35, increment: 100 }
    };
    this.setTab = this.setTab.bind(this);
    this.loadSamples = this.loadSamples.bind(this);
    this.uploadFiles = this.uploadFiles.bind(this);
    this.trainForecast = this.trainForecast.bind(this);
    this.runOptimizer = this.runOptimizer.bind(this);
    this.executeApproved = this.executeApproved.bind(this);
  }
  App.prototype = Object.create(React.Component.prototype);
  App.prototype.constructor = App;

  App.prototype.api = function (path, options) {
    options = options || {};
    if (options.body && !(options.body instanceof FormData)) {
      options.headers = Object.assign({ 'Content-Type': 'application/json' }, options.headers || {});
      options.body = JSON.stringify(options.body);
    }
    return fetch(path, options).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (data) {
        if (!response.ok) throw new Error(data.detail || data.message || 'Request failed');
        return data;
      });
    });
  };

  App.prototype.componentDidMount = function () {
    this.refreshSummary();
  };

  App.prototype.setTab = function (tab) {
    this.setState({ tab: tab, error: null, message: null });
    if (tab === 'approvals') this.refreshRecommendations();
  };

  App.prototype.withLoading = function (task, successMessage) {
    var self = this;
    self.setState({ loading: true, error: null, message: null });
    return task().then(function (result) {
      self.setState({ loading: false, message: successMessage || null });
      return result;
    }).catch(function (err) {
      self.setState({ loading: false, error: err.message || String(err) });
      throw err;
    });
  };

  App.prototype.refreshSummary = function () {
    var self = this;
    return self.api('/api/dashboard/summary').then(function (summary) { self.setState({ summary: summary }); });
  };
  App.prototype.refreshIssues = function () {
    var self = this;
    return self.api('/api/ingestion/issues').then(function (issues) { self.setState({ issues: issues }); });
  };
  App.prototype.refreshRecommendations = function () {
    var self = this;
    return self.api('/api/recommendations').then(function (data) { self.setState({ recommendations: data.recommendations || [] }); });
  };

  App.prototype.loadSamples = function () {
    var self = this;
    return self.withLoading(function () {
      return self.api('/api/ingestion/load-samples', { method: 'POST' }).then(function (result) {
        self.setState({ ingestion: result, forecast: null, curves: null, optimizer: null, recommendations: [], execution: null });
        return Promise.all([self.refreshSummary(), self.refreshIssues()]);
      });
    }, 'Sample Meta, Google, Shopify, inventory, and SKU data loaded successfully.');
  };

  App.prototype.uploadFiles = function () {
    var self = this;
    var inputs = [self.metaInput, self.googleInput, self.mappingInput, self.inventoryInput];
    if (inputs.some(function (x) { return !x || !x.files || !x.files[0]; })) {
      self.setState({ error: 'Choose all four CSV files before uploading.' });
      return;
    }
    var form = new FormData();
    form.append('meta_file', self.metaInput.files[0]);
    form.append('google_file', self.googleInput.files[0]);
    form.append('sku_mapping_file', self.mappingInput.files[0]);
    form.append('inventory_file', self.inventoryInput.files[0]);
    if (self.shopifyInput && self.shopifyInput.files && self.shopifyInput.files[0]) form.append('shopify_file', self.shopifyInput.files[0]);
    return self.withLoading(function () {
      return self.api('/api/ingestion/upload', { method: 'POST', body: form }).then(function (result) {
        self.setState({ ingestion: result, forecast: null, curves: null, optimizer: null });
        return Promise.all([self.refreshSummary(), self.refreshIssues()]);
      });
    }, 'Uploaded files were validated and unified.');
  };

  App.prototype.trainForecast = function () {
    var self = this;
    return self.withLoading(function () {
      return self.api('/api/forecast/train', { method: 'POST' }).then(function () {
        return Promise.all([self.api('/api/forecast/results?days=7'), self.api('/api/forecast/curves')]);
      }).then(function (values) {
        self.setState({ forecast: values[0], curves: values[1].curves });
      });
    }, 'Forecast trained and seven-day projections generated.');
  };

  App.prototype.updateParam = function (key, value) {
    var params = Object.assign({}, this.state.params);
    params[key] = Number(value);
    this.setState({ params: params });
  };

  App.prototype.runOptimizer = function () {
    var self = this;
    return self.withLoading(function () {
      return self.api('/api/optimizer/run', { method: 'POST', body: self.state.params }).then(function (result) {
        self.setState({ optimizer: result, recommendations: [] });
        return Promise.all([self.refreshSummary(), self.refreshRecommendations()]);
      });
    }, 'Budget allocation completed with visible constraints and trade-offs.');
  };

  App.prototype.review = function (id, status, adjust) {
    var self = this;
    var comment = window.prompt(status === 'APPROVED' ? 'Optional approval note:' : 'Why are you rejecting this recommendation?', '') || '';
    var body = { comment: comment };
    if (adjust) {
      var rec = self.state.recommendations.filter(function (r) { return r.id === id; })[0];
      var value = window.prompt('Enter adjusted daily budget:', rec ? rec.proposed_budget : '');
      if (value == null || value === '' || isNaN(Number(value))) return;
      body.adjusted_budget = Number(value);
    }
    return self.withLoading(function () {
      return self.api('/api/recommendations/' + id + '/' + (status === 'APPROVED' ? 'approve' : 'reject'), { method: 'POST', body: body }).then(function () {
        return self.refreshRecommendations();
      });
    }, status === 'APPROVED' ? 'Recommendation approved.' : 'Recommendation rejected.');
  };

  App.prototype.generateBrief = function (id) {
    var self = this;
    return self.withLoading(function () {
      return self.api('/api/ai/brief', { method: 'POST', body: { recommendation_id: id } }).then(function (result) {
        var briefs = Object.assign({}, self.state.aiBriefs);
        briefs[id] = result;
        self.setState({ aiBriefs: briefs });
      });
    }, 'Buyer brief generated from validated optimizer output.');
  };

  App.prototype.executeApproved = function () {
    var self = this;
    return self.withLoading(function () {
      return self.api('/api/recommendations/execute', { method: 'POST' }).then(function (result) {
        self.setState({ execution: result, tab: 'execution' });
      });
    }, 'Stubbed execution payloads generated. No ad account was changed.');
  };

  App.prototype.renderHeader = function () {
    var current = TITLES[this.state.tab];
    return h('div', { className: 'topbar' },
      h('div', null, h('h2', null, current[0]), h('p', null, current[1])),
      h('div', { className: 'actions' },
        h('button', { className: 'btn', onClick: this.loadSamples, disabled: this.state.loading }, 'Load Demo Data'),
        h('button', { className: 'btn primary', onClick: this.trainForecast, disabled: this.state.loading || !(this.state.summary && this.state.summary.loaded) }, 'Run Forecast')
      )
    );
  };

  App.prototype.renderOverview = function () {
    var s = this.state.summary;
    if (!s || !s.loaded) return h('div', { className: 'card empty' }, h('h3', null, 'Start the live workflow'), h('p', null, 'Load the included Meta and Google exports to ingest, reconcile, forecast, and optimize the paid-media budget.'), h('button', { className: 'btn primary', onClick: this.loadSamples }, 'Load Demo Data'));
    var k = s.kpis;
    return h('div', null,
      h('div', { className: 'grid kpis' },
        h(KpiCard, { label: 'True Blended ROAS', value: number(k.blended_roas, 2) + 'x', sub: k.blended_roas >= 4 ? 'Store total meets 4.0x target' : 'Store total is below 4.0x target' }),
        h(KpiCard, { label: 'Platform-Reported ROAS', value: number(k.platform_reported_roas, 2) + 'x', sub: 'Before cross-channel de-duplication' }),
        h(KpiCard, { label: 'Shopify Total Revenue', value: money(k.store_total_revenue), sub: pct(k.organic_share) + ' organic share' }),
        h(KpiCard, { label: 'Paid Media Spend', value: money(k.spend), sub: number(k.records, 0) + ' unified rows' }),
        h(KpiCard, { label: 'New Customer CPA', value: money(k.nc_cpa), sub: 'Prospecting + retargeting' }),
        h(KpiCard, { label: 'Attribution Gap', value: money(k.attribution_gap), sub: 'Platform claims minus store total' })
      ),
      h('div', { className: 'grid two section' },
        h('div', { className: 'card' },
          h('h3', null, 'Platform performance'),
          h(DataTable, { rows: s.platforms, columns: [
            { key: 'platform', label: 'Platform', render: function (v) { return h(Pill, null, v); } },
            { key: 'spend', label: 'Spend', render: money },
            { key: 'revenue', label: 'Revenue', render: money },
            { key: 'roas', label: 'Attributed ROAS', render: function (v) { return number(v, 2) + 'x'; } },
            { key: 'reported_roas', label: 'Reported ROAS', render: function (v) { return number(v, 2) + 'x'; } },
            { key: 'nc_cpa', label: 'NC-CPA', render: money },
            { key: 'utilization', label: 'Utilization', render: pct }
          ] })
        ),
        h('div', { className: 'card' },
          h('h3', null, 'Inventory guardrails'),
          s.inventory.map(function (i) {
            return h('div', { className: 'metric-row', key: i.canonical_sku },
              h('span', null, h('strong', null, i.product_name), h('div', { className: 'kpi-sub' }, i.canonical_sku)),
              h('strong', null, h(Pill, { kind: riskClass(i.stockout_risk) }, i.stockout_risk), h('div', { className: 'kpi-sub' }, number(i.days_of_inventory, 0) + ' days'))
            );
          })
        )
      ),
      this.renderUtilizationFlags(s),
      h('div', { className: 'card section' },
        h('h3', null, 'Campaign efficiency'),
        h(DataTable, { rows: s.campaigns, columns: [
          { key: 'campaign_name', label: 'Campaign' },
          { key: 'platform', label: 'Platform', render: function (v) { return h(Pill, null, v); } },
          { key: 'audience_type', label: 'Audience' },
          { key: 'canonical_sku', label: 'SKU' },
          { key: 'avg_daily_spend', label: 'Avg. Spend', render: money },
          { key: 'roas', label: 'ROAS', render: function (v) { return h('strong', { className: v >= 4 ? 'delta up' : 'delta down' }, number(v, 2) + 'x'); } },
          { key: 'nc_cpa', label: 'NC-CPA', render: money },
          { key: 'utilization', label: 'Utilization', render: pct },
          { key: 'utilization_flag', label: 'Budget Flag', render: function (v, row) { return utilizationPill(row); } }
        ] })
      )
    );
  };

  App.prototype.renderUtilizationFlags = function (s) {
    var k = s.kpis;
    var flagged = (s.campaigns || []).filter(function (c) { return c.utilization_flag && c.utilization_flag !== 'HEALTHY'; });
    return h('div', { className: 'card section' },
      h('h3', null, 'Budget waste & underspend flags'),
      h('p', { className: 'kpi-sub' },
        'Two-sided check against the utilization criterion. Campaigns capped at ' + pct(0.98, 0) +
        ' of budget on ' + pct(0.30, 0) + '+ of days while beating ' + number(k.target_roas, 1) +
        'x are underfunded; campaigns delivering full budget below target are wasting cash.'
      ),
      h('div', { className: 'grid quad', style: { marginTop: '12px' } },
        h(KpiCard, { label: 'Budget Utilization', value: pct(k.budget_utilization), sub: 'Target is 100% efficient utilization' }),
        h(KpiCard, { label: 'Wasted Spend', value: money(k.wasted_spend), sub: number(k.wasting_campaigns, 0) + ' campaigns at full delivery below target' }),
        h(KpiCard, { label: 'Unspent Budget', value: money(k.unspent_budget), sub: number(k.underspending_campaigns, 0) + ' campaigns not delivering' }),
        h(KpiCard, { label: 'Capped & Efficient', value: number(k.capped_campaigns, 0), sub: 'Hitting caps above target — revenue left on the table' })
      ),
      flagged.length
        ? h('div', { style: { marginTop: '14px' } }, flagged.map(function (c) {
            return h('div', { className: 'metric-row', key: c.campaign_id },
              h('span', null,
                h('strong', null, c.campaign_name),
                h('div', { className: 'kpi-sub' }, c.utilization_action)
              ),
              h('strong', null,
                utilizationPill(c),
                h('div', { className: 'kpi-sub' }, pct(c.utilization) + ' utilization · ' + number(c.capped_days, 0) + ' capped days · ' + number(c.roas, 2) + 'x ROAS')
              )
            );
          }))
        : h('div', { className: 'kpi-sub', style: { marginTop: '14px' } }, 'No campaign is currently wasting budget or underspending.')
    );
  };

  App.prototype.renderIngestion = function () {
    var r = this.state.ingestion;
    var issues = this.state.issues;
    return h('div', null,
      h('div', { className: 'grid two' },
        h('div', { className: 'card' },
          h('h3', null, 'Fast demo path'),
          h('p', null, 'Load the included synthetic exports. They intentionally contain mismatched schemas, duplicate rows, missing values, date gaps, and attribution conflicts.'),
          h('button', { className: 'btn primary', onClick: this.loadSamples, disabled: this.state.loading }, 'Ingest Included Samples')
        ),
        h('div', { className: 'card' },
          h('h3', null, 'Upload custom exports'),
          h('div', { className: 'upload-grid' },
            h('div', { className: 'file' }, h('label', null, 'Meta CSV'), h('input', { type: 'file', accept: '.csv', ref: function (el) { this.metaInput = el; }.bind(this) })),
            h('div', { className: 'file' }, h('label', null, 'Google CSV'), h('input', { type: 'file', accept: '.csv', ref: function (el) { this.googleInput = el; }.bind(this) })),
            h('div', { className: 'file' }, h('label', null, 'SKU mapping CSV'), h('input', { type: 'file', accept: '.csv', ref: function (el) { this.mappingInput = el; }.bind(this) })),
            h('div', { className: 'file' }, h('label', null, 'Inventory CSV'), h('input', { type: 'file', accept: '.csv', ref: function (el) { this.inventoryInput = el; }.bind(this) })),
            h('div', { className: 'file' }, h('label', null, 'Shopify daily CSV (optional)'), h('input', { type: 'file', accept: '.csv', ref: function (el) { this.shopifyInput = el; }.bind(this) }))
          ),
          h('div', { style: { marginTop: '12px' } }, h('button', { className: 'btn', onClick: this.uploadFiles, disabled: this.state.loading }, 'Validate & Upload'))
        )
      ),
      r ? h('div', { className: 'grid kpis section' },
        h(KpiCard, { label: 'Rows Loaded', value: number(r.rows_loaded, 0), sub: 'Unified campaign records' }),
        h(KpiCard, { label: 'Quality Score', value: number(r.quality_score, 1) + '%', sub: 'Observable quality result' }),
        h(KpiCard, { label: 'Duplicates Removed', value: number(r.duplicates_removed, 0), sub: 'Exact duplicates' }),
        h(KpiCard, { label: 'Values Imputed', value: number(r.missing_values_imputed, 0), sub: 'Campaign median' }),
        h(KpiCard, { label: 'Attribution Conflicts', value: number(r.attribution_conflicts, 0), sub: '>15% platform variance' }),
        h(KpiCard, { label: 'Store Days Loaded', value: number(r.store_days_loaded, 0), sub: 'Shopify source-of-truth rows' })
      ) : null,
      h('div', { className: 'card section' },
        h('h3', null, 'Data-quality issue register'),
        issues && issues.issues.length ? h(DataTable, { rows: issues.issues, columns: [
          { key: 'severity', label: 'Severity', render: function (v) { return h(Pill, { kind: v === 'HIGH' ? 'bad' : v === 'MEDIUM' ? 'warn' : '' }, v); } },
          { key: 'type', label: 'Type' },
          { key: 'platform', label: 'Platform' },
          { key: 'campaign_id', label: 'Campaign' },
          { key: 'row_reference', label: 'Reference' },
          { key: 'message', label: 'Actionable Detail' }
        ] }) : h('div', { className: 'empty' }, 'Load or upload data to populate validation findings.')
      )
    );
  };

  App.prototype.renderForecast = function () {
    var f = this.state.forecast;
    if (!f) return h('div', { className: 'card empty' }, h('h3', null, 'Generate the seven-day forecast'), h('p', null, 'The backend trains an XGBoost revenue model using a time-based holdout, then exposes confidence intervals and channel-specific budget-response curves.'), h('button', { className: 'btn primary', onClick: this.trainForecast, disabled: this.state.loading || !(this.state.summary && this.state.summary.loaded) }, 'Train & Forecast'));
    var first = f.campaigns[0];
    var dailyTotals = {};
    f.campaigns.forEach(function (campaign) {
      campaign.daily.forEach(function (d) {
        if (!dailyTotals[d.date]) dailyTotals[d.date] = { y: 0, lower: 0, upper: 0 };
        dailyTotals[d.date].y += d.revenue;
        dailyTotals[d.date].lower += d.lower;
        dailyTotals[d.date].upper += d.upper;
      });
    });
    var chart = Object.keys(dailyTotals).sort().map(function (date) { return { label: date.slice(5), y: dailyTotals[date].y }; });
    var lower = Object.keys(dailyTotals).sort().map(function (date) { return { label: date.slice(5), y: dailyTotals[date].lower }; });
    return h('div', null,
      h('div', { className: 'grid kpis' },
        h(KpiCard, { label: 'Forecast Store Revenue', value: money(f.summary.forecast_store_revenue), sub: 'Paid + organic; ' + f.summary.days + '-day horizon' }),
        h(KpiCard, { label: 'Forecast Spend', value: money(f.summary.forecast_spend), sub: 'Current spend run-rate' }),
        h(KpiCard, { label: 'Forecast Blended ROAS', value: number(f.summary.forecast_roas, 2) + 'x', sub: 'Attributed ROAS ' + number(f.summary.forecast_attributed_roas, 2) + 'x' }),
        h(KpiCard, { label: 'Forecast NC-CPA', value: money(f.summary.forecast_nc_cpa), sub: number(f.summary.forecast_new_customers, 0) + ' new customers' }),
        h(KpiCard, { label: 'Validation MAPE', value: number(f.model.mape, 1) + '%', sub: 'R² ' + number(f.model.r2, 3) })
      ),
      h('div', { className: 'grid two section' },
        h('div', { className: 'card' },
          h('h3', null, 'Paid-attributed seven-day revenue forecast'),
          h(SimpleLineChart, { values: chart, secondValues: lower, moneyAxis: true }),
          h('div', { className: 'kpi-sub' }, 'Orange: forecast revenue. Blue: lower bound of the 80% residual interval.')
        ),
        h('div', { className: 'card' },
          h('h3', null, 'Model trust summary'),
          h(MetricRow, { label: 'Model', value: f.model.name }),
          h(MetricRow, { label: 'Validation MAE', value: money(f.model.mae) }),
          h(MetricRow, { label: 'Validation MAPE', value: number(f.model.mape, 2) + '%' }),
          h(MetricRow, { label: 'Validation R²', value: number(f.model.r2, 3) }),
          h(MetricRow, { label: 'Uncertainty', value: f.model.interval }),
          h(MetricRow, { label: 'Validation design', value: f.model.validation_design })
        )
      ),
      h('div', { className: 'card section' },
        h('h3', null, 'Campaign forecast'),
        h(DataTable, { rows: f.campaigns, columns: [
          { key: 'campaign_name', label: 'Campaign' },
          { key: 'platform', label: 'Platform', render: function (v) { return h(Pill, null, v); } },
          { key: 'forecast_spend', label: 'Spend', render: money },
          { key: 'forecast_revenue', label: 'Revenue', render: money },
          { key: 'forecast_roas', label: 'ROAS', render: function (v) { return number(v, 2) + 'x'; } },
          { key: 'forecast_nc_cpa', label: 'NC-CPA', render: money },
          { key: 'confidence', label: 'Confidence', render: function (v) { return h(Pill, { kind: v === 'HIGH' ? 'good' : 'warn' }, v); } },
          { key: 'stockout_risk', label: 'Inventory', render: function (v) { return h(Pill, { kind: riskClass(v) }, v); } }
        ] })
      )
    );
  };

  App.prototype.renderOptimizer = function () {
    var o = this.state.optimizer;
    var p = this.state.params;
    var self = this;
    var curves = this.state.curves || [];
    var selectedId = this.state.selectedCurveId;
    var selectedCurve = curves.length
      ? curves.filter(function (c) { return c.campaign_id === selectedId; })[0]
        || curves.filter(function (c) { return c.campaign_id === 'G200'; })[0]
        || curves[0]
      : null;
    var curveValues = selectedCurve ? selectedCurve.points.map(function (point) { return { label: money(point.budget), y: point.revenue }; }) : [];
    var platforms = curves.reduce(function (acc, c) { if (acc.indexOf(c.platform) === -1) acc.push(c.platform); return acc; }, []).sort();
    return h('div', null,
      h('div', { className: 'card' },
        h('h3', null, 'Optimization controls'),
        h('div', { className: 'control-grid' },
          this.renderControl('Target blended ROAS', 'target_roas', p.target_roas, 0.1),
          this.renderControl('Max new-customer CPA', 'max_nc_cpa', p.max_nc_cpa, 1),
          this.renderControl('Max budget change', 'max_change_pct', p.max_change_pct, 0.05),
          this.renderControl('Min prospecting share', 'min_prospecting_share', p.min_prospecting_share, 0.05),
          this.renderControl('Allocation increment', 'increment', p.increment, 25)
        ),
        h('div', { style: { marginTop: '14px' } }, h('button', { className: 'btn primary', onClick: this.runOptimizer, disabled: this.state.loading || !this.state.forecast }, 'Run Allocation'))
      ),
      selectedCurve ? h('div', { className: 'grid two section' },
        h('div', { className: 'card' },
          h('div', { className: 'curve-header' },
            h('h3', null, selectedCurve.campaign_name + ' budget-response curve'),
            h('select', {
              className: 'curve-select',
              value: selectedCurve.campaign_id,
              onChange: function (e) { self.setState({ selectedCurveId: e.target.value }); }
            }, platforms.map(function (platform) {
              return h('optgroup', { key: platform, label: platform }, curves.filter(function (c) {
                return c.platform === platform;
              }).map(function (c) {
                return h('option', { key: c.campaign_id, value: c.campaign_id }, c.campaign_name + (c.identified ? '' : ' (frozen)'));
              }));
            }))
          ),
          h(SimpleLineChart, { values: curveValues, moneyAxis: true }),
          h('div', { className: 'kpi-sub' }, selectedCurve.identified ? 'Curve fitted from observed spend and paid-attributed revenue; XGBoost calibrates the forecast baseline.' : 'Curve not identifiable; campaign is frozen by the optimizer.')
        ),
        h('div', { className: 'card' },
          h('h3', null, 'Curve signals'),
          h(MetricRow, { label: 'Configured daily budget', value: money(selectedCurve.current_budget) }),
          h(MetricRow, { label: 'Recent average daily spend', value: money(selectedCurve.current_spend) }),
          h(MetricRow, { label: 'Budget utilization', value: pct(selectedCurve.current_utilization) }),
          h(MetricRow, { label: 'Current daily revenue', value: money(selectedCurve.current_revenue) }),
          h(MetricRow, { label: 'Current ROAS', value: number(selectedCurve.current_roas, 2) + 'x' }),
          h(MetricRow, { label: 'Curve identified', value: h(Pill, { kind: selectedCurve.identified ? 'good' : 'bad' }, selectedCurve.identified ? 'YES' : 'NO') }),
          h(MetricRow, { label: 'Observed spend range', value: money(selectedCurve.spend_observed_min) + '–' + money(selectedCurve.spend_observed_max) }),
          h(MetricRow, { label: 'Spend variation (CV)', value: pct(selectedCurve.spend_cv) }),
          h(MetricRow, { label: 'Curve fit R²', value: selectedCurve.fit_r2 == null ? 'Not identified' : number(selectedCurve.fit_r2, 3) }),
          h(MetricRow, { label: 'Half-spend recovery error', value: selectedCurve.half_spend_recovery_error_pct == null ? '—' : number(selectedCurve.half_spend_recovery_error_pct, 1) + '%' }),
          h(MetricRow, { label: 'Inventory risk', value: selectedCurve.stockout_risk }),
          h(MetricRow, { label: 'Days of inventory', value: number(selectedCurve.days_of_inventory, 0) })
        )
      ) : null,
      curves.length ? h('div', { className: 'card section' },
        h('h3', null, 'Cross-channel curve comparison'),
        h('p', { className: 'kpi-sub' }, 'Each campaign gets its own fitted saturation curve. Half-spend is the daily spend at which the campaign reaches half of its ceiling revenue — lower means it saturates sooner, so Meta and Google scale differently.'),
        h(DataTable, { rows: curves, columns: [
          { key: 'campaign_name', label: 'Campaign' },
          { key: 'platform', label: 'Platform', render: function (v) { return h(Pill, null, v); } },
          { key: 'identified', label: 'Curve', render: function (v) { return h(Pill, { kind: v ? 'good' : 'bad' }, v ? 'FITTED' : 'FROZEN'); } },
          { key: 'fitted_half_spend', label: 'Half-spend', render: function (v) { return v == null ? '—' : money(v); } },
          { key: 'fitted_vmax', label: 'Revenue ceiling', render: function (v) { return v == null ? '—' : money(v); } },
          { key: 'current_roas', label: 'Current ROAS', render: function (v) { return number(v, 2) + 'x'; } },
          { key: 'spend_cv', label: 'Spend CV', render: pct },
          { key: 'fit_r2', label: 'Fit R²', render: function (v) { return v == null ? '—' : number(v, 3); } }
        ] })
      ) : null,
      o ? h('div', { className: 'section' },
        h('div', { className: 'grid kpis' },
          h(KpiCard, { label: 'Projected ROAS', value: number(o.summary.projected_roas, 2) + 'x', sub: 'From ' + number(o.summary.current_roas, 2) + 'x' }),
          h(KpiCard, { label: 'Daily Revenue Lift', value: money(o.summary.revenue_lift), sub: number(o.summary.roas_lift_pct, 1) + '% ROAS lift' }),
          h(KpiCard, { label: 'Projected NC-CPA', value: money(o.summary.projected_nc_cpa), sub: 'From ' + money(o.summary.current_nc_cpa) }),
          h(KpiCard, { label: 'Budget Preserved', value: money(o.summary.proposed_budget), sub: 'Expected spend ' + money(o.summary.current_spend) + ' → ' + money(o.summary.projected_spend) }),
          h(KpiCard, { label: 'Prospecting Share', value: pct(o.summary.prospecting_share), sub: 'Minimum ' + pct(p.min_prospecting_share) }),
          h(KpiCard, { label: 'Frozen Campaigns', value: number(o.summary.frozen_campaign_count, 0), sub: 'Left at current budget — unidentified curve, or no safe increment inside the tested range' })
        ),
        h('div', { className: 'grid two section' },
          h('div', { className: 'card' }, h('h3', null, 'Constraint checks'), Object.keys(o.constraints).map(function (key) { return h(MetricRow, { key: key, label: key.replace(/_/g, ' '), value: h(Pill, { kind: o.constraints[key] ? 'good' : 'bad' }, o.constraints[key] ? 'PASS' : 'REVIEW') }); })),
          h('div', { className: 'card' }, h('h3', null, 'Next action'), h('p', null, 'The optimizer has created individual campaign changes. Continue to the Approval Center to adjust and approve them before generating execution payloads.'), h('button', { className: 'btn primary', onClick: this.setTab.bind(this, 'approvals') }, 'Review Recommendations'))
        )
      ) : null
    );
  };

  App.prototype.renderControl = function (label, key, value, step) {
    return h('div', { className: 'control', key: key }, h('label', null, label), h('input', { type: 'number', step: step, value: value, onChange: function (e) { this.updateParam(key, e.target.value); }.bind(this) }));
  };

  App.prototype.renderApprovals = function () {
    var self = this;
    var recs = this.state.recommendations || [];
    if (!recs.length) return h('div', { className: 'card empty' }, h('h3', null, 'No recommendations yet'), h('p', null, 'Run the forecast and budget optimizer first.'), h('button', { className: 'btn primary', onClick: this.setTab.bind(this, 'optimizer') }, 'Open Optimizer'));
    return h('div', null,
      recs.map(function (r) {
        var brief = self.state.aiBriefs[r.id];
        return h('div', { className: 'recommendation', key: r.id },
          h('div', { className: 'recommendation-head' },
            h('div', null, h('h4', null, r.campaign_name), h('div', { className: 'kpi-sub' }, r.platform + ' · ' + r.audience_type + ' · ' + r.canonical_sku)),
            h(Pill, { kind: riskClass(r.status) }, r.status)
          ),
          h('div', { className: 'rec-metrics' },
            h('div', { className: 'rec-metric' }, h('small', null, 'Current budget'), h('strong', null, money(r.current_budget))),
            h('div', { className: 'rec-metric' }, h('small', null, 'Proposed budget'), h('strong', { className: r.budget_change > 0 ? 'delta up' : 'delta down' }, money(r.proposed_budget))),
            h('div', { className: 'rec-metric' }, h('small', null, 'Marginal ROAS'), h('strong', null, number(r.marginal_roas, 2) + 'x')),
            h('div', { className: 'rec-metric' }, h('small', null, 'Revenue impact'), h('strong', { className: r.projected_revenue_change >= 0 ? 'delta up' : 'delta down' }, money(r.projected_revenue_change)))
          ),
          h('p', null, r.explanation),
          r.risk_flags && r.risk_flags.length ? h('div', null, r.risk_flags.map(function (risk) { return h(Pill, { key: risk, kind: 'warn' }, risk); })) : null,
          brief ? h('div', { className: 'banner', style: { marginTop: '12px' } }, h('strong', null, 'Buyer brief (' + brief.mode + '): '), brief.brief) : null,
          h('div', { className: 'rec-actions' },
            h('button', { className: 'btn small good', onClick: self.review.bind(self, r.id, 'APPROVED', false), disabled: r.status !== 'PENDING' }, 'Approve'),
            h('button', { className: 'btn small', onClick: self.review.bind(self, r.id, 'APPROVED', true), disabled: r.status !== 'PENDING' }, 'Adjust & Approve'),
            h('button', { className: 'btn small bad', onClick: self.review.bind(self, r.id, 'REJECTED', false), disabled: r.status !== 'PENDING' }, 'Reject'),
            h('button', { className: 'btn small', onClick: self.generateBrief.bind(self, r.id) }, 'Generate AI Brief')
          )
        );
      }),
      h('div', { className: 'card section' }, h('h3', null, 'Controlled execution'), h('p', null, 'Only approved recommendations are converted into platform payloads. The demo uses stubbed execution and never changes a real ad account.'), h('button', { className: 'btn primary', onClick: this.executeApproved }, 'Generate Execution Payloads'))
    );
  };

  App.prototype.renderExecution = function () {
    var e = this.state.execution;
    if (!e) return h('div', { className: 'card empty' }, h('h3', null, 'No execution payloads'), h('p', null, 'Approve one or more recommendations, then generate the safe platform payloads.'), h('button', { className: 'btn primary', onClick: this.setTab.bind(this, 'approvals') }, 'Open Approval Center'));
    return h('div', null,
      h('div', { className: 'grid two' },
        h(KpiCard, { label: 'Payloads Generated', value: number(e.executed, 0), sub: 'Execution mode: STUBBED' }),
        h('div', { className: 'card' }, h('h3', null, 'Safety boundary'), h('p', null, 'These payloads demonstrate the final integration contract. A production connector would add platform authentication, idempotency, rate limiting, retries, and audit controls.'))
      ),
      h('div', { className: 'card section' },
        h('h3', null, 'Approved API payloads'),
        e.payloads.length ? e.payloads.map(function (payload, idx) { return h('pre', { key: idx, style: { background: '#071018', padding: '14px', borderRadius: '10px', overflow: 'auto', border: '1px solid #263746' } }, JSON.stringify(payload, null, 2)); }) : h('div', { className: 'empty' }, 'No approved recommendations were found.')
      )
    );
  };

  App.prototype.renderContent = function () {
    if (this.state.tab === 'overview') return this.renderOverview();
    if (this.state.tab === 'ingestion') return this.renderIngestion();
    if (this.state.tab === 'forecast') return this.renderForecast();
    if (this.state.tab === 'optimizer') return this.renderOptimizer();
    if (this.state.tab === 'approvals') return this.renderApprovals();
    return this.renderExecution();
  };

  App.prototype.render = function () {
    var self = this;
    return h('div', { className: 'app' },
      h('aside', { className: 'sidebar' },
        h('div', { className: 'brand' }, h('div', { className: 'brand-mark' }, 'TC'), h('div', null, h('h1', null, 'True Classic'), h('small', null, 'Paid Media AI'))),
        h('div', { className: 'nav' }, NAV.map(function (item) { return h('button', { key: item[0], className: self.state.tab === item[0] ? 'active' : '', onClick: self.setTab.bind(self, item[0]) }, item[1]); })),
        h('div', { className: 'sidebar-foot' }, 'Human-in-the-loop prototype', h('br'), 'Meta + Google · USD · Stubbed execution')
      ),
      h('main', { className: 'main' },
        this.renderHeader(),
        this.state.loading ? h('div', { className: 'banner' }, h('span', { className: 'loader' }), 'Running the pipeline…') : null,
        this.state.error ? h('div', { className: 'banner error' }, this.state.error) : null,
        this.state.message ? h('div', { className: 'banner success' }, this.state.message) : null,
        this.renderContent()
      )
    );
  };

  ReactDOM.render(h(App), document.getElementById('root'));
})();
