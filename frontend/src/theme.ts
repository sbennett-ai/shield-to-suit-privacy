export const colors = {
  background: "#050505",
  surface: "#0F1115",
  surfaceElevated: "#161B22",
  border: "#1F2937",
  primary: "#2563EB",        // Blue (law enforcement primary)
  primaryHover: "#1E40AF",
  primaryDark: "#0B1E47",
  fire: "#DC2626",           // Fire / EMS
  fireDark: "#450A0A",
  textPrimary: "#FFFFFF",
  textSecondary: "#9CA3AF",
  textInverse: "#FFFFFF",
  textOnPrimary: "#FFFFFF",
  danger: "#DC2626",
  success: "#16A34A",
};

export const spacing = { xs: 4, sm: 8, md: 16, lg: 24, xl: 32, xxl: 48 };
export const radius = { sm: 4, md: 6, lg: 12 };

// Per-category color: Fire/EMS = red; everything else = blue
export const categoryColor = (category: string | undefined): string => {
  if (!category) return colors.primary;
  const c = category.toLowerCase();
  if (c.includes("fire") || c.includes("ems")) return colors.fire;
  return colors.primary;
};

export const categoryDark = (category: string | undefined): string => {
  if (!category) return colors.primaryDark;
  const c = category.toLowerCase();
  if (c.includes("fire") || c.includes("ems")) return colors.fireDark;
  return colors.primaryDark;
};
