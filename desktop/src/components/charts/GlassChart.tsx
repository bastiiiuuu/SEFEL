import { forwardRef } from 'react';
import ReactECharts from 'echarts-for-react';
import type { EChartsOption } from 'echarts';
import { cn } from '../../utils/cn';
import { useThemeStore } from '../../stores/themeStore';
import { fluidMotion, useReducedAppMotion } from '../../theme/motion';

const chartOptions = { renderer: 'canvas' as const };

export interface GlassChartProps {
  option: EChartsOption;
  height?: number | string;
  className?: string;
  loading?: boolean;
  emptyMessage?: string;
  isEmpty?: boolean;
}

export const GlassChart = forwardRef<ReactECharts, GlassChartProps>(
  (
    {
      option,
      height = 300,
      className,
      loading = false,
      isEmpty = false,
      emptyMessage = 'Sin datos disponibles',
    },
    ref
  ) => {
    const theme = useThemeStore((state) => state.theme);
    const reduced = useReducedAppMotion();
    const isDark =
      theme === 'dark' ||
      (theme === 'system' &&
        typeof window !== 'undefined' &&
        window.matchMedia('(prefers-color-scheme: dark)').matches);

    const tooltipBg = isDark ? 'rgba(25, 28, 31, 0.95)' : 'rgba(255, 255, 255, 0.95)';
    const tooltipBorder = isDark ? 'rgba(255, 255, 255, 0.12)' : 'rgba(0, 0, 0, 0.12)';
    const tooltipTextColor = isDark ? '#E6E8EB' : '#20242A';
    const textColor = isDark ? '#A1A6AD' : '#545D68';

    // Merge base glass/theme styling into option
    const mergedOption: EChartsOption = {
      ...option,
      animation: !reduced,
      animationDuration: reduced ? 0 : fluidMotion.chart,
      animationDurationUpdate: reduced ? 0 : fluidMotion.chart,
      animationEasing: 'cubicOut',
      animationEasingUpdate: 'cubicOut',
      backgroundColor: 'transparent',
      color: ['#aa566a', '#657b89', '#9b846c', '#748877', '#80688d'],
      textStyle: {
        fontFamily: 'Inter, Segoe UI, system-ui, sans-serif',
        color: textColor,
      },
      tooltip: {
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        borderWidth: 1,
        textStyle: {
          color: tooltipTextColor,
          fontSize: 12,
        },
        padding: [8, 12],
        extraCssText:
          'backdrop-filter: blur(12px); border-radius: 8px; box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.25);',
        ...option.tooltip,
      },
    };

    if (isEmpty) {
      return (
        <div
          style={{ height }}
          className={cn(
            'flex flex-col items-center justify-center rounded-xl border border-dashed border-gray-300 p-4 text-sm text-gray-500 dark:border-white/10 dark:text-gray-400',
            className
          )}
        >
          <p className="text-center">{emptyMessage}</p>
        </div>
      );
    }

    return (
      <div className={cn('relative w-full overflow-hidden', className)}>
        <ReactECharts
          ref={ref}
          option={mergedOption}
          style={{ height, width: '100%' }}
          showLoading={loading}
          loadingOption={{
            text: 'Cargando datos...',
            color: '#A6252D',
            textColor: isDark ? '#A1A6AD' : '#545D68',
            maskColor: isDark ? 'rgba(18, 20, 22, 0.6)' : 'rgba(241, 242, 244, 0.6)',
            zlevel: 10,
          }}
          opts={chartOptions}
        />
      </div>
    );
  }
);

GlassChart.displayName = 'GlassChart';
