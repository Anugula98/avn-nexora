import {
  ArrowDownToLine, ArrowRight, Box, Building2, Check, CreditCard, ChevronDown, ChevronLeft, ChevronRight, ChevronUp, CircleCheck, CircleDashed,
  CircleHelp, Clock, Cog, Download, ExternalLink, Eye, FileText, FlaskConical, Gauge, GitCompare, Headphones, Heart, Hexagon, ImageOff, Info, Landmark, LayoutGrid,
  List, LoaderCircle, LockKeyhole, Mail, MapPin, Maximize, Menu, Minimize, Minus, Moon, Package, Pause, PenTool, Phone, Play, Plug, Plus,
  Printer, ReceiptIndianRupee, RotateCcw, RotateCcwSquare, RotateCwSquare, Rotate3d, Ruler, ScanLine, Search, Shapes, ShieldCheck, ShoppingCart, SlidersHorizontal, Smartphone, Sparkles, Spool, Star, Sun,
  Thermometer, Trash2, TriangleAlert, Truck, Undo2, Upload, UserRound, Wallet, Waves, Weight, Wrench, X, ZoomIn, ZoomOut, type LucideIcon,
} from "lucide-react";

/**
 * Every icon in the shop, by meaning. One meaning has one icon, and no icon has two meanings.
 * Import icons from here, not from lucide-react. Sizes: 16, 20 or 24.
 */
export const icons = {
  // What we sell
  printers: Printer,
  scanners: ScanLine,
  filaments: Spool,
  resins: FlaskConical,
  accessories: Wrench,
  spareParts: Cog,
  customPrint: Upload,
  personalised: PenTool,
  corporate: Building2,
  category: Shapes, // a category without an icon of its own

  // Shopping
  compare: GitCompare,
  quickView: Eye,
  wishlist: Heart,
  rating: Star,
  cart: ShoppingCart,
  orders: Package,
  quotations: FileText,
  invoices: ReceiptIndianRupee,
  returns: Undo2,
  delivery: Truck,
  warranty: ShieldCheck,
  support: Headphones,
  securePayment: LockKeyhole,
  payment: CreditCard,
  upi: Smartphone,
  bank: Landmark,
  wallet: Wallet,
  account: UserRound,

  // Pictures and 3D
  noImage: ImageOff,
  model: Box,
  view3d: Rotate3d,
  zoomIn: ZoomIn,
  zoomOut: ZoomOut,
  fullscreen: Maximize,
  exitFullscreen: Minimize,
  reset: RotateCcw,
  turnLeft: RotateCcwSquare,
  turnRight: RotateCwSquare,
  play: Play,
  pause: Pause,

  // Controls
  menu: Menu,
  close: X,
  search: Search,
  filters: SlidersHorizontal,
  grid: LayoutGrid,
  list: List,
  light: Sun,
  dark: Moon,
  next: ArrowRight,
  up: ChevronUp,
  down: ChevronDown,
  left: ChevronLeft,
  right: ChevronRight,
  plus: Plus,
  minus: Minus,
  remove: Trash2,
  download: Download,
  external: ExternalLink,

  // Messages
  loading: LoaderCircle,
  done: CircleCheck,
  check: Check, // a finished step, inside a filled circle
  info: Info,
  warning: TriangleAlert,
  unknown: CircleHelp,
  mail: Mail,
  phone: Phone,
  location: MapPin,
  clock: Clock,
  unverified: CircleDashed,
} satisfies Record<string, LucideIcon>;

/** By the icon that staff choose for a key fact in Django admin (ProductKeyFact.Icon). */
export const factIcons: Record<string, LucideIcon | undefined> = {
  check: Check,
  flex: Waves,
  shield: ShieldCheck,
  grip: Hexagon,
  flat: ArrowDownToLine,
  heat: Thermometer,
  speed: Gauge,
  size: Ruler,
  finish: Sparkles,
  weight: Weight,
  power: Plug,
};

/** By the product type that the API gives. */
export const productTypeIcons: Record<string, LucideIcon | undefined> = {
  printer: icons.printers,
  scanner: icons.scanners,
  filament: icons.filaments,
  resin: icons.resins,
  accessory: icons.accessories,
  spare_part: icons.spareParts,
  service: icons.customPrint,
};

export type { LucideIcon };
