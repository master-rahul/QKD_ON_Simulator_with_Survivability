clc;
clear;
close all;

figure('Units','inches','Position',[1 1 6 4]);
hold on;
grid on;
box on;

file_list = ["DPP_RFR_FF", "DPP_MDR_FF", "DPP_MHR_FF", "DPP_LAR_FF", "DPP_MIX_FF"];

poly_order = 2;
frame_len = 7;

markers     = {'o','s','p','^','d'};
line_styles = {'-','--',':','-.','-'};

colors = [
    0.00 0.45 0.74;  % blue
    0.85 0.33 0.10;  % orange
    0.47 0.67 0.19;  % green
    0.49 0.18 0.56;  % purple
    0.93 0.69 0.13;  % yellow
];

for i = 1:length(file_list)
    item = file_list(i);
    file_path = sprintf('../src/metrics_allocator/allocator_metrics_%s.csv', item);
    data = readtable(file_path);

    allocated = data.allocated;
    traffic_load = data.traffic_load;

    success_allocated = sgolayfilt(allocated, poly_order, frame_len);

    plot(traffic_load, success_allocated, ...
        'LineWidth', 1.6, ...
        'DisplayName', item, ...
        'Marker', markers{i}, ...
        'LineStyle', line_styles{i}, ...
        'Color', colors(i,:), ...
        'MarkerSize', 5);
end

xlabel('Traffic Load');
ylabel('Number of Requests Allocated');
ylim([15 23]);
yticks(15:1:30);
title('Traffic Load vs Allocated Requests');

legend('Location','northwest','Interpreter','none','FontSize',12);
set(gca,'FontSize',16);

hold off;

set(gcf,'PaperUnits','inches');
set(gcf,'PaperPosition',[0 0 6 4]);
set(gcf,'PaperSize',[6 4]);

print(gcf,'allocation_rfr.pdf','-dpdf','-r300');



avg_values = zeros(length(file_list),1);

for i = 1:length(file_list)
    file_path = sprintf('../src/metrics_allocator/allocator_metrics_%s.csv', file_list(i));
    data = readtable(file_path);
    avg_values(i) = mean(data.allocated);
end

total_avg = sum(avg_values);

% ---- Print percentage contribution ----
for i = 1:length(file_list)
    percentage = (avg_values(i) / total_avg) * 100;
    fprintf('%s -> Average Allocation Share: %.2f%%\n', ...
            file_list(i), percentage);
end