import 'dart:math' as math;
import 'dart:ui' as ui;
import 'package:flutter/material.dart';
import 'package:flutter/physics.dart';
import 'package:flutter/services.dart';

/// Input surface for a sliding selection. The container provides the visual
/// response after landing; keyboard focus and hover remain available.
class LiquidGlassSelectionItem extends InkWell {
  const LiquidGlassSelectionItem({
    super.key,
    required super.onTap,
    required super.child,
    super.enableFeedback,
    super.customBorder = const StadiumBorder(),
  }) : super(
         splashFactory: NoSplash.splashFactory,
         highlightColor: Colors.transparent,
       );

  /// Preserves Material button sizing, keyboard activation and disabled states.
  static TextButton button({
    Key? key,
    required VoidCallback? onPressed,
    required Widget child,
    ButtonStyle? style,
  }) => TextButton(
    key: key,
    onPressed: onPressed,
    style: (style ?? const ButtonStyle()).copyWith(
      splashFactory: NoSplash.splashFactory,
      overlayColor: WidgetStateProperty.resolveWith(
        (states) => states.contains(WidgetState.pressed)
            ? Colors.transparent
            : style?.overlayColor?.resolve(states),
      ),
      backgroundBuilder: (context, states, content) =>
          content ?? const SizedBox.shrink(),
    ),
    child: child,
  );
}

/// Shared Liquid Glass sliding selection layer governed by `doc/project-theme.md`.
///
/// Renders a single translucent frosted glass capsule with a fine continuous
/// specular rim highlight behind the active item. On selection change, the
/// capsule glides to the new target rect using underdamped spring physics,
/// stretches along the movement axis proportionally to velocity, and rebounds
/// elastically into place. Supports 1D horizontal, 1D vertical, and 2D grid
/// layouts, and degrades cleanly when reduced motion is enabled.
class LiquidGlassSelectionContainer extends StatefulWidget {
  const LiquidGlassSelectionContainer({
    required this.selectedIndex,
    required this.itemCount,
    required this.borderRadius,
    required this.accentColor,
    required this.builder,
    this.reducedMotion,
    this.selectionIndicator,
    this.borderBeam = false,
    this.capsuleOpacity = 1.0,
    super.key,
  });

  final int selectedIndex;
  final int itemCount;
  final double borderRadius;
  final Color accentColor;
  final bool? reducedMotion;
  final Widget? selectionIndicator;
  final bool borderBeam;
  final double capsuleOpacity;
  final Widget Function(BuildContext context, List<GlobalKey> itemKeys) builder;

  /// Compact choices wrap by content, or share equal columns and row heights.
  static Widget options({
    required List<({String label, bool selected, VoidCallback? action})>
    choices,
    int? columns,
    double gap = 6,
    double borderRadius = 12,
  }) => Builder(
    builder: (context) {
      assert(columns == null || columns > 0);
      final accent = Theme.of(context).colorScheme.primary;
      final onSurface = Theme.of(context).colorScheme.onSurface;
      return DecoratedBox(
        decoration: BoxDecoration(
          color: Colors.black.withValues(alpha: 0.28),
          borderRadius: BorderRadius.circular(borderRadius + 3),
          border: Border.all(
            color: Colors.white.withValues(alpha: 0.08),
            width: 0.8,
          ),
        ),
        child: Padding(
          padding: const EdgeInsets.all(3),
          child: LiquidGlassSelectionContainer(
            selectedIndex: choices.indexWhere((choice) => choice.selected),
            itemCount: choices.length,
            accentColor: accent,
            borderRadius: borderRadius,
            capsuleOpacity: choices.every((choice) => choice.action == null)
                ? .48
                : 1,
            builder: (context, keys) {
              Widget option(int index) {
                final choice = choices[index];
                return Semantics(
                  key: keys[index],
                  selected: choice.selected,
                  inMutuallyExclusiveGroup: true,
                  child: LiquidGlassSelectionItem.button(
                    style: TextButton.styleFrom(
                      minimumSize: const Size(0, 42),
                      padding: const EdgeInsets.symmetric(
                        horizontal: 10,
                        vertical: 8,
                      ),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(borderRadius),
                      ),
                      foregroundColor: choice.selected
                          ? const Color(0xFFF5FAFF)
                          : onSurface.withValues(alpha: 0.78),
                      textStyle: TextStyle(
                        fontSize: 13,
                        fontWeight: choice.selected
                            ? FontWeight.w600
                            : FontWeight.w500,
                      ),
                    ),
                    onPressed: choice.action,
                    child: Text(choice.label, textAlign: TextAlign.center),
                  ),
                );
              }

              if (columns == null) {
                return Wrap(
                  spacing: gap,
                  runSpacing: gap,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [for (var i = 0; i < choices.length; i++) option(i)],
                );
              }
              return Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  for (var row = 0; row < choices.length; row += columns) ...[
                    if (row > 0) SizedBox(height: gap),
                    IntrinsicHeight(
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          for (var col = 0; col < columns; col++) ...[
                            if (col > 0) SizedBox(width: gap),
                            Expanded(
                              child: row + col < choices.length
                                  ? option(row + col)
                                  : const SizedBox.shrink(),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ],
                ],
              );
            },
          ),
        ),
      );
    },
  );

  @override
  State<LiquidGlassSelectionContainer> createState() =>
      _LiquidGlassSelectionContainerState();
}

class _LiquidGlassSelectionContainerState
    extends State<LiquidGlassSelectionContainer>
    with TickerProviderStateMixin {
  static const _spring = SpringDescription(
    mass: 1.0,
    stiffness: 260.0,
    damping: 17.5,
  );

  final _containerKey = GlobalKey();
  late List<GlobalKey> _itemKeys;
  late final AnimationController _springController;

  AnimationController? _beamController;
  AnimationController? _arrivalSheen;
  Rect? _fromRect;
  Rect? _toRect;
  final _currentRect = ValueNotifier<Rect?>(null);
  bool _measureScheduled = false;
  bool _pendingAnimate = false;

  bool get _reducedMotion =>
      widget.reducedMotion ?? MediaQuery.disableAnimationsOf(context);

  @override
  void initState() {
    super.initState();
    _itemKeys = List.generate(widget.itemCount, (_) => GlobalKey());
    _springController = AnimationController.unbounded(vsync: this)
      ..addListener(_onTick);
    _scheduleMeasure(animate: false);
  }

  @override
  void didUpdateWidget(covariant LiquidGlassSelectionContainer oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.selectedIndex != widget.selectedIndex ||
        oldWidget.itemCount != widget.itemCount ||
        oldWidget.borderBeam != widget.borderBeam) {
      _arrivalSheen?.reset();
    }
    if (oldWidget.borderBeam != widget.borderBeam ||
        oldWidget.selectedIndex != widget.selectedIndex ||
        oldWidget.reducedMotion != widget.reducedMotion) {
      _syncBeam();
    }
    if (oldWidget.itemCount != widget.itemCount) {
      _springController.stop();
      _itemKeys = List.generate(widget.itemCount, (_) => GlobalKey());
      _fromRect = null;
      _toRect = null;
      _currentRect.value = null;
      _scheduleMeasure(animate: false);
      return;
    }
    if (oldWidget.selectedIndex != widget.selectedIndex) {
      // A plan beam belongs to the active card even during a quick switch.
      _scheduleMeasure(animate: !widget.borderBeam && !_reducedMotion);
    } else if (!_springController.isAnimating) {
      _scheduleMeasure(animate: false);
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _syncBeam();
    if (_reducedMotion) _springController.stop();
    if (_reducedMotion || !TickerMode.valuesOf(context).enabled) {
      _arrivalSheen?.reset();
    }
    _scheduleMeasure(animate: false);
  }

  void _syncBeam() {
    if (!widget.borderBeam ||
        widget.selectedIndex < 0 ||
        _reducedMotion ||
        !TickerMode.valuesOf(context).enabled) {
      _beamController?.stop();
      return;
    }
    final beam = _beamController ??= AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 3600),
    );
    if (!beam.isAnimating) beam.repeat();
  }

  void _scheduleMeasure({required bool animate}) {
    if (animate) _pendingAnimate = true;
    if (_measureScheduled) return;
    _measureScheduled = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _measureScheduled = false;
      final shouldAnimate = _pendingAnimate;
      _pendingAnimate = false;
      if (!mounted) return;
      final target = _measureRect(widget.selectedIndex);
      if (target == null) {
        _springController.stop();
        _fromRect = _toRect = null;
        _currentRect.value = null;
        return;
      }
      final previous = _currentRect.value ?? _toRect;
      if (!shouldAnimate || previous == null || _reducedMotion) {
        if (_springController.isAnimating && !_reducedMotion) {
          _toRect = target;
          return;
        }
        _springController.stop();
        _fromRect = target;
        _toRect = target;
        _currentRect.value = target;
        return;
      }
      if ((previous.left - target.left).abs() < 0.5 &&
          (previous.top - target.top).abs() < 0.5 &&
          (previous.width - target.width).abs() < 0.5 &&
          (previous.height - target.height).abs() < 0.5) {
        // A quick reverse can target the visible rect while the old spring
        // is still heading elsewhere. Cancel it before declaring arrival.
        _springController.stop();
        _fromRect = _toRect = target;
        _currentRect.value = target;
        return;
      }
      _fromRect = previous;
      _toRect = target;
      final index = widget.selectedIndex;
      final motion = _springController.animateWith(
        SpringSimulation(_spring, 0.0, 1.0, 0.0),
      );
      if (!widget.borderBeam) {
        // A retargeted spring cancels its TickerFuture, so it cannot flash
        // the old destination. Never run a separate, timer-based press effect.
        motion.then<void>((_) {
          if (!mounted ||
              widget.selectedIndex != index ||
              widget.borderBeam ||
              _reducedMotion ||
              !TickerMode.valuesOf(context).enabled) {
            return;
          }
          _currentRect.value = _toRect;
          if (_arrivalSheen == null) {
            setState(() {
              _arrivalSheen = AnimationController(
                vsync: this,
                duration: const Duration(milliseconds: 340),
              );
            });
          }
          _arrivalSheen!.forward(from: 0);
        });
      }
    });
  }

  Rect? _measureRect(int index) {
    if (index < 0 || index >= _itemKeys.length) return null;
    final containerObj = _containerKey.currentContext?.findRenderObject();
    final itemObj = _itemKeys[index].currentContext?.findRenderObject();
    if (containerObj is! RenderBox ||
        !containerObj.hasSize ||
        itemObj is! RenderBox ||
        !itemObj.hasSize) {
      return null;
    }
    final topLeft = itemObj.localToGlobal(Offset.zero, ancestor: containerObj);
    return topLeft & itemObj.size;
  }

  void _onTick() {
    final from = _fromRect;
    final to = _toRect;
    if (from == null || to == null) return;

    final progress = _springController.value;
    final velocity = _springController.velocity;

    final baseRect = Rect.lerp(from, to, progress)!;
    final delta = to.center - from.center;
    final dist = delta.distance;

    // Velocity-coupled directional liquid stretch: elongates along travel axis
    // while subtly slimming the perpendicular axis, then rebounds elastically.
    final speedFactor = (velocity.abs() / 5.0).clamp(0.0, 1.0);
    final stretch = dist > 1.0
        ? math.min(dist * 0.34, 30.0) * speedFactor
        : 0.0;
    final dirX = dist > 1.0 ? delta.dx.abs() / dist : 0.0;
    final dirY = dist > 1.0 ? delta.dy.abs() / dist : 0.0;

    final extraW = stretch * dirX - stretch * 0.16 * dirY;
    final extraH = stretch * dirY - stretch * 0.16 * dirX;

    final morphed = Rect.fromCenter(
      center: baseRect.center,
      width: math.max(12.0, baseRect.width + extraW),
      height: math.max(12.0, baseRect.height + extraH),
    );

    _currentRect.value = morphed;
  }

  @override
  void dispose() {
    _springController.removeListener(_onTick);
    _springController.dispose();
    _currentRect.dispose();
    _beamController?.dispose();
    _arrivalSheen?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return NotificationListener<SizeChangedLayoutNotification>(
      onNotification: (_) {
        _scheduleMeasure(animate: false);
        return false;
      },
      child: SizeChangedLayoutNotifier(
        child: Stack(
          key: _containerKey,
          clipBehavior: Clip.none,
          children: [
            Positioned.fill(
              child: IgnorePointer(
                child: RepaintBoundary(
                  child: ValueListenableBuilder<Rect?>(
                    valueListenable: _currentRect,
                    child: Opacity(
                      opacity: widget.capsuleOpacity.clamp(0.0, 1.0),
                      child: LiquidGlassCapsule(
                        borderRadius: widget.borderRadius,
                        accentColor: widget.accentColor,
                        beam: widget.borderBeam && !_reducedMotion
                            ? _beamController
                            : null,
                        staticRim: widget.borderBeam && _reducedMotion,
                        arrivalSheen: !widget.borderBeam && !_reducedMotion
                            ? _arrivalSheen
                            : null,
                        child: widget.selectionIndicator,
                      ),
                    ),
                    builder: (context, rect, glass) => rect == null
                        ? const SizedBox.shrink()
                        : Stack(
                            clipBehavior: Clip.none,
                            children: [
                              Positioned.fromRect(rect: rect, child: glass!),
                            ],
                          ),
                  ),
                ),
              ),
            ),
            widget.builder(context, _itemKeys),
          ],
        ),
      ),
    );
  }
}

/// Translucent frosted glass capsule with a fine continuous specular rim highlight.
class LiquidGlassCapsule extends StatelessWidget {
  const LiquidGlassCapsule({
    required this.borderRadius,
    required this.accentColor,
    this.useBackdropFilter = false,
    this.child,
    this.beam,
    this.arrivalSheen,
    this.staticRim = false,
    super.key,
  });

  final double borderRadius;
  final Color accentColor;
  final bool useBackdropFilter;
  final Widget? child;
  final Animation<double>? beam;
  final Animation<double>? arrivalSheen;
  final bool staticRim;

  @override
  Widget build(BuildContext context) {
    final radius = BorderRadius.circular(borderRadius);
    final body = CustomPaint(
      foregroundPainter: GlassRimHighlightPainter(
        borderRadius: borderRadius,
        accentColor: accentColor,
        beam: beam,
        arrivalSheen: arrivalSheen,
        staticRim: staticRim,
      ),
      child: DecoratedBox(
        decoration: BoxDecoration(
          borderRadius: radius,
          gradient: LiquidGlassTone.primary.gradient(accentColor),
        ),
        child: child,
      ),
    );

    return DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: radius,
        boxShadow: [
          BoxShadow(
            color: accentColor.withValues(alpha: 0.16),
            blurRadius: 16,
            spreadRadius: -4,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: ClipRRect(
        borderRadius: radius,
        child: useBackdropFilter
            ? BackdropFilter(
                filter: ui.ImageFilter.blur(sigmaX: 12, sigmaY: 12),
                child: body,
              )
            : body,
      ),
    );
  }
}

/// The home controls are the source of the glass materials.
enum LiquidGlassTone {
  primary,
  active,
  secondary,
  plain,
  gold,
  report;

  Gradient? gradient(Color accent) {
    if (this == plain) return null;
    if (this == secondary) {
      return const LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        colors: [Color(0xCC1E2632), Color(0xBD151B24), Color(0xB310151D)],
        stops: [0, .52, 1],
      );
    }
    if (this == active) {
      return LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        colors: [
          Color.alphaBlend(
            accent.withValues(alpha: .46),
            const Color(0xE0102030),
          ),
          Color.alphaBlend(
            accent.withValues(alpha: .32),
            const Color(0xD60C1826),
          ),
          Color.alphaBlend(
            accent.withValues(alpha: .22),
            const Color(0xCC0A131E),
          ),
        ],
        stops: const [0, .5, 1],
      );
    }
    if (this == gold) {
      return const LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        colors: [Color(0xE7F0CC91), Color(0xE6E9C487), Color(0xDFDFB67A)],
      );
    }
    if (this == report) {
      return LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        colors: [
          Color.alphaBlend(
            accent.withValues(alpha: .18),
            const Color(0xC2101620),
          ),
          Color.alphaBlend(
            accent.withValues(alpha: .10),
            const Color(0xB80D131C),
          ),
        ],
      );
    }
    return LinearGradient(
      begin: Alignment.topLeft,
      end: Alignment.bottomRight,
      colors: [
        Color.alphaBlend(
          accent.withValues(alpha: .34),
          const Color(0xD90E1A27),
        ),
        Color.alphaBlend(
          accent.withValues(alpha: .22),
          const Color(0xCC0B1420),
        ),
        Color.alphaBlend(
          accent.withValues(alpha: .14),
          const Color(0xC4091019),
        ),
      ],
    );
  }

  double get rim => switch (this) {
    plain => 0,
    secondary => .68,
    report => .72,
    active => 1.0,
    _ => .95,
  };
}

/// Reusable smoked Liquid Glass grouped card with a single 1.0px hairline rim.
/// Uses pure vector gradient + rim highlight (no BackdropFilter) so scrollable
/// pages and dense Bento layouts stay smooth at 60/120fps.
class LiquidGlassCard extends StatelessWidget {
  const LiquidGlassCard({
    required this.child,
    required this.accentColor,
    this.borderRadius = 18,
    this.rimIntensity = 0.62,
    this.gradient,
    this.padding = EdgeInsets.zero,
    super.key,
  });

  final Widget child;
  final Color accentColor;
  final double borderRadius;
  final double rimIntensity;
  final Gradient? gradient;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) {
    final radius = BorderRadius.circular(borderRadius);
    final fill = gradient ??
        const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            Color(0xD419212C),
            Color(0xC8131A23),
            Color(0xBF0F151D),
          ],
          stops: [0.0, 0.52, 1.0],
        );
    return CustomPaint(
      foregroundPainter: GlassRimHighlightPainter(
        borderRadius: borderRadius,
        accentColor: accentColor,
        intensity: rimIntensity,
      ),
      child: ClipRRect(
        borderRadius: radius,
        child: DecoratedBox(
          decoration: BoxDecoration(
            borderRadius: radius,
            gradient: fill,
          ),
          child: Padding(padding: padding, child: child),
        ),
      ),
    );
  }
}

class LiquidGlassActionCapsule extends StatefulWidget {
  const LiquidGlassActionCapsule({
    required this.child,
    required this.accentColor,
    this.onTap,
    this.tone = LiquidGlassTone.secondary,
    this.borderRadius = 999,
    this.enabled = true,
    this.hapticFeedback = true,
    this.disabledOpacity = .48,
    this.materialPressed = false,
    this.minHeight,
    this.useBackdropFilter = false,
    super.key,
  });

  final Widget child;
  final Color accentColor;
  final VoidCallback? onTap;
  final LiquidGlassTone tone;
  final double borderRadius;
  final bool enabled;
  final bool hapticFeedback;
  final double disabledOpacity;
  final bool materialPressed;
  final double? minHeight;
  final bool useBackdropFilter;

  /// Material retains focus, semantics, shortcuts, hit testing and its ink layer.
  static ButtonStyle materialStyle(
    LiquidGlassTone tone, {
    Color? accentColor,
    bool useBackdropFilter = false,
  }) => ButtonStyle(
    backgroundColor: const WidgetStatePropertyAll(Colors.transparent),
    shadowColor: const WidgetStatePropertyAll(Colors.transparent),
    surfaceTintColor: const WidgetStatePropertyAll(Colors.transparent),
    elevation: const WidgetStatePropertyAll(0),
    // The painter owns the single rim. A Material side here would paint it twice.
    side: const WidgetStatePropertyAll(BorderSide.none),
    shape: const WidgetStatePropertyAll(StadiumBorder()),
    backgroundBuilder: (context, states, child) => LiquidGlassActionCapsule(
      tone: tone,
      accentColor: accentColor ?? Theme.of(context).colorScheme.primary,
      enabled: !states.contains(WidgetState.disabled),
      materialPressed: states.contains(WidgetState.pressed),
      useBackdropFilter: useBackdropFilter,
      child: child ?? const SizedBox.shrink(),
    ),
  );

  @override
  State<LiquidGlassActionCapsule> createState() =>
      _LiquidGlassActionCapsuleState();
}

class _LiquidGlassActionCapsuleState extends State<LiquidGlassActionCapsule>
    with TickerProviderStateMixin {
  static const _spring = SpringDescription(
    mass: 1.0,
    stiffness: 320.0,
    damping: 16.5,
  );

  AnimationController? _springController;
  AnimationController? _sheenController;
  bool _pressed = false;
  double _scaleX = 1.0;
  double _scaleY = 1.0;

  bool get _active => widget.enabled;

  @override
  void didUpdateWidget(covariant LiquidGlassActionCapsule oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!_active) {
      _resetMotion();
    } else if (widget.materialPressed != oldWidget.materialPressed) {
      if (widget.materialPressed) {
        _handleTapDown();
      } else {
        _releaseSpring(triggerSheen: false);
      }
    }
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) _resetMotion();
  }

  void _resetMotion() {
    _pressed = false;
    _springController?.stop();
    _sheenController?.reset();
    _scaleX = _scaleY = 1;
  }

  void _onSpringTick() {
    if (!mounted) return;
    final val = _springController!.value;
    final vel = _springController!.velocity;
    // Directional liquid squish & rebound: slight horizontal elongation on release.
    final stretch = (vel / 48.0).clamp(-0.045, 0.055);
    setState(() {
      _scaleX = (val + stretch).clamp(0.92, 1.06);
      _scaleY = (val - stretch * 0.55).clamp(0.92, 1.05);
    });
  }

  void _handleTapDown() {
    if (!_active || MediaQuery.disableAnimationsOf(context)) {
      if (_active) _pressed = true;
      return;
    }
    _pressed = true;
    _springController?.stop();
    setState(() {
      _scaleX = 0.968;
      _scaleY = 0.955;
    });
  }

  void _releaseSpring({required bool triggerSheen}) {
    if (!_pressed && !triggerSheen) return;
    _pressed = false;
    if (MediaQuery.disableAnimationsOf(context)) {
      if (_scaleX != 1.0 || _scaleY != 1.0) {
        setState(() {
          _scaleX = 1.0;
          _scaleY = 1.0;
        });
      }
      return;
    }
    final spring = _springController ??= (AnimationController.unbounded(
      vsync: this,
      value: 1,
    )..addListener(_onSpringTick));
    spring.animateWith(
      SpringSimulation(_spring, _scaleX, 1.0, triggerSheen ? 1.8 : 0.6),
    );
    if (triggerSheen) {
      final sheen = _sheenController ??= AnimationController(
        vsync: this,
        duration: const Duration(milliseconds: 520),
      );
      sheen.forward(from: 0);
    }
  }

  void _handleTap() {
    if (!_active) return;
    if (widget.hapticFeedback) HapticFeedback.selectionClick();
    _releaseSpring(triggerSheen: true);
    widget.onTap?.call();
  }

  @override
  void dispose() {
    _springController?.removeListener(_onSpringTick);
    _springController?.dispose();
    _sheenController?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final sheen = _sheenController;
    final radius = BorderRadius.circular(widget.borderRadius);
    final gradient = widget.tone.gradient(widget.accentColor);

    final innerContent = Stack(
      fit: StackFit.passthrough,
      alignment: Alignment.center,
      children: [
        if (gradient != null)
          Positioned.fill(
            child: AnimatedContainer(
              duration: MediaQuery.disableAnimationsOf(context)
                  ? Duration.zero
                  : const Duration(milliseconds: 200),
              curve: Curves.easeOutCubic,
              decoration: BoxDecoration(
                borderRadius: radius,
                gradient: gradient,
              ),
            ),
          ),
        if (_active &&
            sheen != null &&
            !MediaQuery.disableAnimationsOf(context))
          Positioned.fill(
            child: IgnorePointer(
              child: AnimatedBuilder(
                animation: sheen,
                builder: (context, _) {
                  if (!sheen.isAnimating && sheen.value == 0.0) {
                    return const SizedBox.shrink();
                  }
                  final t = Curves.easeOutCubic.transform(sheen.value);
                  if (t >= 0.995) return const SizedBox.shrink();
                  return DecoratedBox(
                    decoration: BoxDecoration(gradient: _glassSweep(t)),
                  );
                },
              ),
            ),
          ),
        ConstrainedBox(
          constraints: BoxConstraints(minHeight: widget.minHeight ?? 0),
          child: widget.child,
        ),
      ],
    );

    final clippedBody = widget.tone == LiquidGlassTone.plain && sheen == null
        ? innerContent
        : ClipRRect(
            borderRadius: radius,
            child: widget.useBackdropFilter
                ? BackdropFilter(
                    filter: ui.ImageFilter.blur(sigmaX: 12, sigmaY: 12),
                    child: innerContent,
                  )
                : innerContent,
          );

    final paintedCapsule = widget.tone == LiquidGlassTone.plain
        ? clippedBody
        : CustomPaint(
            foregroundPainter: GlassRimHighlightPainter(
              borderRadius: widget.borderRadius,
              accentColor: widget.accentColor,
              intensity:
                  widget.tone.rim *
                  (_pressed || MediaQuery.highContrastOf(context) ? 1.2 : 1.0),
            ),
            child: clippedBody,
          );

    final primary =
        widget.tone == LiquidGlassTone.primary ||
        widget.tone == LiquidGlassTone.active ||
        widget.tone == LiquidGlassTone.gold;
    final capsule = (primary || widget.useBackdropFilter) && _active
        ? DecoratedBox(
            decoration: BoxDecoration(
              borderRadius: radius,
              boxShadow: [
                BoxShadow(
                  color: primary
                      ? widget.accentColor.withValues(alpha: .20)
                      : const Color(0x47000000),
                  blurRadius: primary ? 16 : 12,
                  spreadRadius: -4,
                  offset: Offset(0, primary ? 6 : 4),
                ),
              ],
            ),
            child: paintedCapsule,
          )
        : paintedCapsule;
    // Keep the label, progress indicator and focus subtree mounted across taps.
    final surface = Transform(
      alignment: Alignment.center,
      transformHitTests: false,
      transform: Matrix4.diagonal3Values(_scaleX, _scaleY, 1),
      child: capsule,
    );
    final interactive = widget.onTap == null
        ? surface
        : Material(
            type: MaterialType.transparency,
            child: InkWell(
              borderRadius: radius,
              onTap: _active ? _handleTap : null,
              enableFeedback: false,
              splashFactory: NoSplash.splashFactory,
              onHighlightChanged: (pressed) {
                if (pressed) {
                  _handleTapDown();
                } else {
                  _releaseSpring(triggerSheen: false);
                }
              },
              child: surface,
            ),
          );

    return Opacity(
      opacity: widget.enabled ? 1.0 : widget.disabledOpacity,
      child: interactive,
    );
  }
}

LinearGradient _glassSweep(double progress) {
  final shift = ui.lerpDouble(-1.4, 1.4, progress)!;
  return LinearGradient(
    begin: Alignment(shift - .55, -.45),
    end: Alignment(shift + .55, .45),
    colors: [
      Colors.transparent,
      Colors.white.withValues(alpha: math.sin(progress * math.pi) * .30),
      Colors.transparent,
    ],
  );
}

/// Global Material ink factory that paints a sweeping Liquid Glass sheen across
/// standard [FilledButton], [ElevatedButton], [OutlinedButton], and [TextButton]
/// controls across the entire app instead of a flat Material ripple circle.
class LiquidGlassSplashFactory extends InteractiveInkFeatureFactory {
  const LiquidGlassSplashFactory();

  @override
  InteractiveInkFeature create({
    required MaterialInkController controller,
    required RenderBox referenceBox,
    required Offset position,
    required Color color,
    required TextDirection textDirection,
    bool containedInkWell = false,
    RectCallback? rectCallback,
    BorderRadius? borderRadius,
    ShapeBorder? customBorder,
    double? radius,
    VoidCallback? onRemoved,
  }) {
    if (WidgetsBinding
        .instance
        .platformDispatcher
        .accessibilityFeatures
        .disableAnimations) {
      return NoSplash.splashFactory.create(
        controller: controller,
        referenceBox: referenceBox,
        position: position,
        color: color,
        textDirection: textDirection,
        onRemoved: onRemoved,
      );
    }
    return _LiquidGlassInkFeature(
      controller: controller,
      referenceBox: referenceBox,
      position: position,
      color: color,
      containedInkWell: containedInkWell,
      rectCallback: rectCallback,
      borderRadius: borderRadius,
      customBorder: customBorder,
      onRemoved: onRemoved,
    );
  }
}

class _LiquidGlassInkFeature extends InteractiveInkFeature {
  _LiquidGlassInkFeature({
    required super.controller,
    required super.referenceBox,
    required Offset position,
    required super.color,
    required bool containedInkWell,
    RectCallback? rectCallback,
    BorderRadius? borderRadius,
    super.customBorder,
    super.onRemoved,
  }) : _position = position,
       _containedInkWell = containedInkWell,
       _rectCallback = rectCallback,
       _borderRadius = borderRadius ?? BorderRadius.zero {
    _sweep = AnimationController(
      duration: const Duration(milliseconds: 420),
      vsync: controller.vsync,
    )..addListener(controller.markNeedsPaint);
    _fade =
        AnimationController(
            duration: const Duration(milliseconds: 220),
            vsync: controller.vsync,
          )
          ..addListener(controller.markNeedsPaint)
          ..forward();
    controller.addInkFeature(this);
  }

  final Offset _position;
  final bool _containedInkWell;
  final RectCallback? _rectCallback;
  final BorderRadius _borderRadius;
  bool _disposed = false;
  late final AnimationController _sweep;
  late final AnimationController _fade;

  @override
  void confirm() {
    _sweep.forward(from: 0.0).then<void>((_) {
      if (!_disposed && _fade.status != AnimationStatus.dismissed) {
        _fade.reverse().then<void>((_) => dispose());
      }
    });
  }

  @override
  void cancel() {
    _fade.reverse().then<void>((_) => dispose());
  }

  @override
  void dispose() {
    if (_disposed) return;
    _disposed = true;
    _sweep.dispose();
    _fade.dispose();
    super.dispose();
  }

  @override
  void paintFeature(Canvas canvas, Matrix4 transform) {
    final rect = _rectCallback?.call() ?? (Offset.zero & referenceBox.size);
    final sweepProgress = Curves.easeOutCubic.transform(_sweep.value);
    final fadeAlpha = _fade.value;
    if (fadeAlpha <= 0.005) return;

    canvas.save();
    canvas.transform(transform.storage);

    final RRect? rrect = customBorder != null
        ? null
        : (_containedInkWell
              ? _borderRadius.toRRect(rect)
              : RRect.fromRectAndRadius(
                  rect,
                  Radius.circular(rect.shortestSide * 0.5),
                ));

    if (customBorder != null) {
      canvas.clipPath(customBorder!.getOuterPath(rect));
    } else if (rrect != null) {
      canvas.clipRRect(rrect);
    }

    // Gentle frosted press glow around touch origin
    final baseAlpha = (0.14 * fadeAlpha * (1.0 - sweepProgress * 0.5)).clamp(
      0.0,
      1.0,
    );
    canvas.drawCircle(
      _position,
      math.max(rect.width, rect.height) * 0.72,
      Paint()
        ..shader =
            RadialGradient(
              colors: [
                Colors.white.withValues(alpha: baseAlpha),
                color.withValues(alpha: baseAlpha * 0.65),
                Colors.transparent,
              ],
            ).createShader(
              Rect.fromCircle(
                center: _position,
                radius: math.max(rect.width, rect.height) * 0.72,
              ),
            ),
    );

    // Sweeping sliding glass highlight across the capsule when confirmed
    if (sweepProgress > 0.0 && sweepProgress < 1.0) {
      final sheenAlpha = math.sin(sweepProgress * math.pi) * 0.30;
      final shift = ui.lerpDouble(-1.3, 1.3, sweepProgress)!;
      final sweepPaint = Paint()
        ..shader = LinearGradient(
          begin: Alignment(shift - 0.5, -0.4),
          end: Alignment(shift + 0.5, 0.4),
          colors: [
            Colors.transparent,
            Colors.white.withValues(alpha: sheenAlpha),
            Colors.transparent,
          ],
        ).createShader(rect);
      canvas.drawRect(rect, sweepPaint);
    }

    canvas.restore();
  }
}

/// Paints a crisp 1.0px specular hairline rim and subtle curved top meniscus
/// sheen around any Liquid Glass capsule perimeter.
class GlassRimHighlightPainter extends CustomPainter {
  const GlassRimHighlightPainter({
    required this.borderRadius,
    required this.accentColor,
    this.intensity = 1.0,
    this.beam,
    this.arrivalSheen,
    this.staticRim = false,
  }) : assert(beam == null || arrivalSheen == null),
       super(repaint: beam ?? arrivalSheen);

  final double borderRadius;
  final Color accentColor;
  final double intensity;
  final Animation<double>? beam;
  final Animation<double>? arrivalSheen;
  final bool staticRim;

  @override
  void paint(Canvas canvas, Size size) {
    if (intensity <= 0.005 || size.isEmpty) return;
    final rect = Offset.zero & size;
    final clampedRadius = math.min(borderRadius, size.shortestSide * 0.5);
    final outer = RRect.fromRectAndRadius(
      rect.deflate(0.5),
      Radius.circular(math.max(0, clampedRadius - 0.5)),
    );

    // Subtle top-half curved glass meniscus refraction sheen (soft fill, not a second border).
    final sheenPaint = Paint()
      ..style = PaintingStyle.fill
      ..shader = LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [
          Colors.white.withValues(alpha: (0.11 * intensity).clamp(0.0, 0.22)),
          Colors.white.withValues(alpha: (0.03 * intensity).clamp(0.0, 0.08)),
          Colors.transparent,
        ],
        stops: const [0.0, 0.34, 0.58],
      ).createShader(rect);
    canvas.drawRRect(outer, sheenPaint);
    final arrival = arrivalSheen?.value ?? 0;
    if (arrival > 0 && arrival < 1) {
      canvas.drawRRect(
        outer,
        Paint()
          ..shader = _glassSweep(
            Curves.easeOutCubic.transform(arrival),
          ).createShader(rect),
      );
    }

    // Single razor-sharp 1.0px continuous specular hairline rim.
    final rimPaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.0;
    if (staticRim) {
      rimPaint.color = accentColor;
    } else if (beam != null) {
      final base = accentColor.withValues(alpha: .32);
      rimPaint.shader = SweepGradient(
        transform: GradientRotation(beam!.value * 2 * math.pi),
        colors: [
          base,
          base,
          accentColor,
          const Color(0xFFFFF8E7),
          accentColor,
          base,
        ],
        stops: const [0, .70, .86, .92, .96, 1],
      ).createShader(rect);
    } else {
      rimPaint.shader = LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        colors: [
          Colors.white.withValues(alpha: (0.42 * intensity).clamp(0.0, 0.72)),
          accentColor.withValues(alpha: (0.36 * intensity).clamp(0.0, 0.65)),
          Colors.white.withValues(alpha: (0.07 * intensity).clamp(0.0, 0.20)),
          Colors.white.withValues(alpha: (0.20 * intensity).clamp(0.0, 0.42)),
        ],
        stops: const [0.0, 0.32, 0.66, 1.0],
      ).createShader(rect);
    }
    canvas.drawRRect(outer, rimPaint);
  }

  @override
  bool shouldRepaint(GlassRimHighlightPainter oldDelegate) =>
      oldDelegate.borderRadius != borderRadius ||
      oldDelegate.accentColor != accentColor ||
      oldDelegate.intensity != intensity ||
      oldDelegate.beam != beam ||
      oldDelegate.arrivalSheen != arrivalSheen ||
      oldDelegate.staticRim != staticRim;
}
