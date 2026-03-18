clc;
clear;
close all;

figure('Units','inches','Position',[1 1 6 4]);
hold on;
grid on;
box on;

file_list = ["NP_LAR_FF", "NP_RFR_FF", "DPP_LAR_FF", "DPP_RFR_FF","SPP_RFR_FF", "TSKRA_SPP_RFR_FF"];

poly_order = 2;
frame_len = 7;

markers     = {'o','s','^','d','v','o'};
line_styles = {'-','--',':','-.','--',':'};

for i = 1:length(file_list)

    item = file_list(i);
    file_path = sprintf('../src/metrics_allocator/allocator_metrics_%s.csv', item);
    data = readtable(file_path);

    blocked = data.blocked;
    traffic_load = data.traffic_load;

    blocked_smooth = sgolayfilt(blocked, poly_order, frame_len);

    % ---- Averages (Raw) ----
    avg_all = mean(blocked);

    idx40 = traffic_load > 40;
    avg_40 = mean(blocked(idx40));

    idx60 = traffic_load > 60;
    avg_60 = mean(blocked(idx60));

    idx80 = traffic_load > 80;
    avg_80 = mean(blocked(idx80));

    fprintf('%s: %.2f | 40: %.2f | 60: %.2f | 80: %.2f\n', ...
        item, avg_all, avg_40, avg_60, avg_80);

    plot(traffic_load, blocked_smooth, ...
        'LineWidth', 2, ...
        'DisplayName', item, ...
        'Marker', markers{i}, ...
        'LineStyle', line_styles{i}, ...
        'MarkerSize', 5);
end

xlabel('Traffic Load');
ylabel('Number of Requests Blocked');
title('Traffic Load vs Blocked Requests');
ylim([0 80])

legend('Location','northwest','Interpreter','none','FontSize',12);
set(gca,'FontSize',16);

hold off;

set(gcf,'PaperUnits','inches');
set(gcf,'PaperPosition',[0 0 6 4]);
set(gcf,'PaperSize',[6 4]);

print(gcf,'blocking_requests.pdf','-dpdf','-r300');