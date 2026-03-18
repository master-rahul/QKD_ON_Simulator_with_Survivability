clc;
clear;
close all;

% ---- Algorithms ----
list_file =["NP_RFR_FF", "NP_LAR_FF", "DPP_RFR_FF", "DPP_LAR_FF","SPP_RFR_FF", "TSKRA_SPP_RFR_FF"];

markers     = {'o','s','^','d','v','o'};
line_styles = {'-','--',':','-.','--',':'};

colors = [
    0.0000 0.4470 0.7410;
    0.8500 0.3250 0.0980;
    0.9290 0.6940 0.1250;
    0.4940 0.1840 0.5560;
    0.4660 0.6740 0.1880;
    0.4660 0.6740 0.5880;
];

poly_order = 2;
frame_len  = 5;

figure('Units','inches','Position',[1 1 6 4]);
hold on;
grid on;
box on;

all_util = [];

for i = 1:length(list_file)

    item = list_file(i);
    file_path = sprintf('../src/metrics_slot/slot_metrics_%s.csv', item);
    data = readtable(file_path);

    traffic_load     = data.traffic_load;
    slot_utilization = data.slot_utilization;

    % ---- Smoothing ----
    if length(slot_utilization) >= frame_len
        util_smooth = sgolayfilt(slot_utilization, poly_order, frame_len);
    else
        util_smooth = slot_utilization;
    end

    util_smooth = min(max(util_smooth,0),1);
    all_util    = [all_util; util_smooth];

    % ---- Convert to percentage ----
    util_percent = slot_utilization * 100;

    % ---- Averages ----
    avg_all = mean(util_percent);

    idx40 = traffic_load > 40;
    avg_40 = mean(util_percent(idx40));

    idx60 = traffic_load > 60;
    avg_60 = mean(util_percent(idx60));

    idx80 = traffic_load > 80;
    avg_80 = mean(util_percent(idx80));

    fprintf('%s: %.2f%% | 40: %.2f%% | 60: %.2f%% | 80: %.2f%%\n', ...
        item, avg_all, avg_40, avg_60, avg_80);

    % ---- Plot ----
    plot(traffic_load, util_smooth, ...
        'LineWidth', 2.0, ...
        'Marker', markers{i}, ...
        'LineStyle', line_styles{i}, ...
        'Color', colors(i,:), ...
        'MarkerFaceColor', colors(i,:), ...
        'MarkerSize', 6, ...
        'DisplayName', item);
end

xlabel('Traffic Load');
ylabel('Time-Slot Utilization');
title('Time-Slot Utilization vs Traffic Load');

xlim([40 max(traffic_load)]);
ylim([min(all_util)*0.95 min(1.05, max(all_util)*1.05)]);

legend('Location','northwest','Interpreter','none','FontSize',12);
set(gca,'FontSize',16);

hold off;

set(gcf,'PaperUnits','inches');
set(gcf,'PaperPosition',[0 0 6 4]);
set(gcf,'PaperSize',[6 4]);

print(gcf,'slot_utilization.pdf','-dpdf','-r300');