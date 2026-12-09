import 'dart:math' as math;
import 'dart:ui' as ui;
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'app_popup_size.dart';
import 'app_pip_popup_observer.dart';
import 'liquid_glass_selection_pill.dart';

Future<T?> showAppBottomSheet<T>({
  required BuildContext context,
  required String title,
  required Widget child,
  bool showCloseButton = false,
  Rect? anchorRect,
}) {
  return showAppBottomSheetSurface<T>(
    context: context,
    anchorRect: anchorRect,
    builder: (sheetContext) {
      return Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const SizedBox(height: 10),
            Center(
              child: Container(
                width: 36,
                height: 4,
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: 0.22),
                  borderRadius: BorderRadius.circular(999),
                ),
              ),
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                Expanded(
                  child: Text(
                    title,
                    style: Theme.of(sheetContext).textTheme.titleMedium
                        ?.copyWith(fontWeight: FontWeight.w800),
                  ),
                ),
                if (showCloseButton)
                  IconButton(
                    tooltip: MaterialLocalizations.of(
                      sheetContext,
                    ).closeButtonLabel,
                    onPressed: () => Navigator.of(sheetContext).pop(),
                    icon: const Icon(Icons.close_rounded, size: 20),
                  ),
              ],
            ),
            const SizedBox(height: 10),
            Flexible(
              fit: FlexFit.loose,
              child: SingleChildScrollView(
                padding: const EdgeInsets.only(bottom: 16),
                child: child,
              ),
            ),
          ],
        ),
      );
    },
  );
}

Future<T?> showAppBottomSheetSurface<T>({
  required BuildContext context,
  required WidgetBuilder builder,
  double? maxWidth,
  double? landscapeMaxWidth,
  bool useAvailableHeight = false,
  bool enableDrag = true,
  bool useRootNavigator = false,
  Rect? anchorRect,
}) {
  final navigator = Navigator.of(context, rootNavigator: useRootNavigator);
  if (AppPipPopupObserver.of(navigator)?.previewOnly == true) {
    return Future<T?>.value();
  }
  return navigator.push(
    createAppSheetRoute<T>(
      context: context,
      navigator: navigator,
      builder: builder,
      anchorRect: anchorRect,
      maxWidth: maxWidth,
      landscapeMaxWidth: landscapeMaxWidth,
      useAvailableHeight: useAvailableHeight,
      enableDrag: enableDrag,
    ),
  );
}

/// A preview editor may position the same card next to the live image.
PopupRoute<T> createAppSheetRoute<T>({
  required BuildContext context,
  required NavigatorState navigator,
  required WidgetBuilder builder,
  Rect? anchorRect,
  double? maxWidth,
  double? landscapeMaxWidth,
  bool useAvailableHeight = false,
  bool enableDrag = true,
  Color? barrierColor,
  TransitionBuilder? placement,
}) {
  return _AnchoredBottomSheetRoute<T>(
    anchorRect: anchorRect,
    maxWidth: maxWidth,
    landscapeMaxWidth: landscapeMaxWidth,
    useAvailableHeight: useAvailableHeight,
    enableDrag: enableDrag,
    reducedMotion: MediaQuery.disableAnimationsOf(context),
    barrierColor: barrierColor ?? Colors.black.withValues(alpha: .45),
    barrierLabel: MaterialLocalizations.of(context).modalBarrierDismissLabel,
    themes: InheritedTheme.capture(from: context, to: navigator.context),
    placement: placement,
    builder: builder,
  );
}

Widget _buildSheetFrame(BuildContext context, WidgetBuilder builder) {
  const radius = BorderRadius.all(Radius.circular(24));
  return CustomPaint(
    foregroundPainter: GlassRimHighlightPainter(
      borderRadius: 24,
      accentColor: Theme.of(context).colorScheme.primary,
      intensity: 0.72,
    ),
    child: ClipRRect(
      borderRadius: radius,
      child: Material(
        color: Colors.transparent,
        child: DecoratedBox(
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xF2151D28), Color(0xED101620), Color(0xEB0C111A)],
            ),
          ),
          child: SizedBox(
            width: double.infinity,
            child: Builder(builder: builder),
          ),
        ),
      ),
    ),
  );
}

/// Modal route that expands smoothly from [anchorRect] into the standard bottom
/// sheet surface on open, and collapses gracefully back into [anchorRect] on
/// close. Uses cached [RepaintBoundary] content and avoids per-frame offscreen
/// `OpacityLayer` FBO allocations so live video underneath stays smooth.
class _AnchoredBottomSheetRoute<T> extends PopupRoute<T> {
  _AnchoredBottomSheetRoute({
    required this.anchorRect,
    required this.maxWidth,
    required this.landscapeMaxWidth,
    required this.useAvailableHeight,
    required this.enableDrag,
    required this.reducedMotion,
    required this.placement,
    required this.themes,
    required Color barrierColor,
    required String barrierLabel,
    required this.builder,
  }) : _barrierColor = barrierColor,
       _barrierLabel = barrierLabel,
       super(traversalEdgeBehavior: TraversalEdgeBehavior.closedLoop);

  final Rect? anchorRect;
  final double? maxWidth, landscapeMaxWidth;
  final bool useAvailableHeight;
  final bool enableDrag;
  final bool reducedMotion;
  final TransitionBuilder? placement;
  final CapturedThemes themes;
  final Color _barrierColor;
  final String _barrierLabel;
  final WidgetBuilder builder;

  @override
  Color? get barrierColor => _barrierColor;

  @override
  bool get barrierDismissible => true;

  @override
  String? get barrierLabel => _barrierLabel;

  @override
  Widget buildModalBarrier() =>
      AppPipPopupObserver.hideInPreview(navigator, super.buildModalBarrier());

  @override
  Duration get transitionDuration =>
      reducedMotion ? Duration.zero : const Duration(milliseconds: 480);

  @override
  Duration get reverseTransitionDuration =>
      reducedMotion ? Duration.zero : const Duration(milliseconds: 400);

  @override
  Widget buildPage(
    BuildContext context,
    Animation<double> animation,
    Animation<double> secondaryAnimation,
  ) {
    final body = _AnchoredSheetBody(
      anchorRect: anchorRect,
      maxWidth: maxWidth,
      landscapeMaxWidth: landscapeMaxWidth,
      useAvailableHeight: useAvailableHeight,
      enableDrag: enableDrag,
      reducedMotion: reducedMotion,
      positioned: placement != null,
      animation: animation,
      builder: builder,
    );
    return AppPipPopupObserver.hideInPreview(
      navigator,
      themes.wrap(placement?.call(context, body) ?? body),
    );
  }
}

class _AnchoredSheetBody extends StatefulWidget {
  const _AnchoredSheetBody({
    required this.anchorRect,
    required this.maxWidth,
    required this.landscapeMaxWidth,
    required this.useAvailableHeight,
    required this.enableDrag,
    required this.reducedMotion,
    required this.positioned,
    required this.animation,
    required this.builder,
  });

  final Rect? anchorRect;
  final double? maxWidth, landscapeMaxWidth;
  final bool useAvailableHeight;
  final bool enableDrag;
  final bool reducedMotion;
  final bool positioned;
  final Animation<double> animation;
  final WidgetBuilder builder;

  @override
  State<_AnchoredSheetBody> createState() => _AnchoredSheetBodyState();
}

class _AnchoredSheetBodyState extends State<_AnchoredSheetBody>
    with SingleTickerProviderStateMixin {
  double _dragOffset = 0;
  late CurvedAnimation _curvedAnimation;
  late final AnimationController _dragSettleController;
  double _dragSettleStart = 0;

  @override
  void initState() {
    super.initState();
    _curvedAnimation = _createCurve(widget.animation);
    _dragSettleController =
        AnimationController(
          vsync: this,
          duration: const Duration(milliseconds: 220),
        )..addListener(() {
          if (!mounted) return;
          final t = Curves.easeOutCubic.transform(_dragSettleController.value);
          setState(() => _dragOffset = _dragSettleStart * (1.0 - t));
        });
  }

  @override
  void didUpdateWidget(covariant _AnchoredSheetBody oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.animation != widget.animation) {
      _curvedAnimation.dispose();
      _curvedAnimation = _createCurve(widget.animation);
    }
  }

  CurvedAnimation _createCurve(Animation<double> parent) => CurvedAnimation(
    parent: parent,
    // Smooth, unhurried expansion and equally graceful collapse without snap.
    curve: Curves.easeOutQuart,
    reverseCurve: Curves.easeInOutCubic,
  );

  @override
  void dispose() {
    _dragSettleController.dispose();
    _curvedAnimation.dispose();
    super.dispose();
  }

  void _onDragUpdate(DragUpdateDetails details) {
    if (!widget.enableDrag) return;
    if (_dragSettleController.isAnimating) _dragSettleController.stop();
    final next = (_dragOffset + details.delta.dy).clamp(0.0, 240.0);
    if (next != _dragOffset) setState(() => _dragOffset = next);
  }

  void _onDragEnd(DragEndDetails details) {
    if (!widget.enableDrag) return;
    final velocity = details.primaryVelocity ?? 0;
    if (_dragOffset > 72 || velocity > 520) {
      Navigator.of(context).maybePop();
    }
    _settleDrag();
  }

  void _settleDrag() {
    if (widget.reducedMotion) {
      setState(() => _dragOffset = 0);
    } else if (_dragOffset > 0) {
      _dragSettleStart = _dragOffset;
      _dragSettleController.forward(from: 0);
    }
  }

  @override
  Widget build(BuildContext context) {
    final accent = Theme.of(context).colorScheme.primary;
    final cachedSheet = RepaintBoundary(
      child: _buildSheetFrame(context, widget.builder),
    );

    final draggable = GestureDetector(
      behavior: HitTestBehavior.translucent,
      onVerticalDragUpdate: widget.enableDrag ? _onDragUpdate : null,
      onVerticalDragEnd: widget.enableDrag ? _onDragEnd : null,
      onVerticalDragCancel: widget.enableDrag ? _settleDrag : null,
      child: Transform.translate(
        offset: Offset(0, _dragOffset),
        child: cachedSheet,
      ),
    );

    final card = widget.reducedMotion
        ? draggable
        : AnimatedBuilder(
            animation: _curvedAnimation,
            builder: (context, child) => _OriginMorphBox(
              progress: _curvedAnimation.value,
              anchorRect: widget.anchorRect,
              dragOffset: _dragOffset,
              surfaceColor: const Color(0xEE101620),
              borderColor: accent.withValues(alpha: .30),
              highlightColor: Color.lerp(accent, Colors.white, .72)!.withValues(alpha: .20),
              targetRadius: 24,
              roundBottomCorners: true,
              child: child!,
            ),
            child: draggable,
          );
    if (widget.positioned) return card;
    final insets = MediaQuery.viewInsetsOf(context);
    final safe = MediaQuery.paddingOf(context);
    return SafeArea(
      bottom: false,
      child: Padding(
        padding: EdgeInsets.fromLTRB(
          12,
          0,
          12,
          math.max(insets.bottom, safe.bottom) + 12,
        ),
        child: Align(
          alignment: Alignment.bottomCenter,
          child: ConstrainedBox(
            constraints: BoxConstraints(
              maxWidth:
                  (MediaQuery.orientationOf(context) == Orientation.landscape
                      ? widget.landscapeMaxWidth
                      : null) ??
                  widget.maxWidth ??
                  appPopupMaxWidth(context),
              maxHeight: widget.useAvailableHeight
                  ? double.infinity
                  : appPopupMaxHeight(context),
            ),
            child: card,
          ),
        ),
      ),
    );
  }
}

/// Morphs a laid-out [RepaintBoundary] sheet cleanly from [anchorRect] into its
/// resting bounds and reverses back into [anchorRect] on dismissal using only
/// cheap vector backdrop + GPU transform/clip (zero per-frame FBO `saveLayer`).
class _OriginMorphBox extends SingleChildRenderObjectWidget {
  const _OriginMorphBox({
    required this.progress,
    required this.anchorRect,
    required this.dragOffset,
    required this.surfaceColor,
    required this.borderColor,
    required this.highlightColor,
    required this.targetRadius,
    required this.roundBottomCorners,
    required super.child,
  });

  final double progress;
  final Rect? anchorRect;
  final double dragOffset;
  final Color surfaceColor;
  final Color borderColor;
  final Color highlightColor;
  final double targetRadius;
  final bool roundBottomCorners;

  @override
  RenderObject createRenderObject(BuildContext context) =>
      _RenderOriginMorphBox(
        progress: progress,
        anchorRect: anchorRect,
        dragOffset: dragOffset,
        surfaceColor: surfaceColor,
        borderColor: borderColor,
        highlightColor: highlightColor,
        targetRadius: targetRadius,
        roundBottomCorners: roundBottomCorners,
      );

  @override
  void updateRenderObject(
    BuildContext context,
    covariant _RenderOriginMorphBox renderObject,
  ) {
    renderObject
      ..progress = progress
      ..anchorRect = anchorRect
      ..dragOffset = dragOffset
      ..surfaceColor = surfaceColor
      ..borderColor = borderColor
      ..highlightColor = highlightColor
      ..targetRadius = targetRadius
      ..roundBottomCorners = roundBottomCorners;
  }
}

class _RenderOriginMorphBox extends RenderProxyBox {
  _RenderOriginMorphBox({
    required double progress,
    required Rect? anchorRect,
    required double dragOffset,
    required Color surfaceColor,
    required Color borderColor,
    required Color highlightColor,
    required double targetRadius,
    required bool roundBottomCorners,
  }) : _progress = progress,
       _anchorRect = anchorRect,
       _dragOffset = dragOffset,
       _surfaceColor = surfaceColor,
       _borderColor = borderColor,
       _highlightColor = highlightColor,
       _targetRadius = targetRadius,
       _roundBottomCorners = roundBottomCorners;

  double _progress;
  set progress(double value) {
    if (_progress == value) return;
    final compositing = alwaysNeedsCompositing;
    _progress = value;
    if (alwaysNeedsCompositing != compositing) markNeedsCompositingBitsUpdate();
    markNeedsPaint();
  }

  Rect? _anchorRect;
  set anchorRect(Rect? value) {
    if (_anchorRect == value) return;
    _anchorRect = value;
    markNeedsPaint();
  }

  double _dragOffset;
  set dragOffset(double value) {
    if (_dragOffset == value) return;
    _dragOffset = value;
    markNeedsPaint();
  }

  Color _surfaceColor;
  set surfaceColor(Color value) {
    if (_surfaceColor == value) return;
    _surfaceColor = value;
    markNeedsPaint();
  }

  Color _borderColor;
  set borderColor(Color value) {
    if (_borderColor == value) return;
    _borderColor = value;
    markNeedsPaint();
  }

  Color _highlightColor;
  set highlightColor(Color value) {
    if (_highlightColor == value) return;
    _highlightColor = value;
    markNeedsPaint();
  }

  double _targetRadius;
  set targetRadius(double value) {
    if (_targetRadius == value) return;
    _targetRadius = value;
    markNeedsPaint();
  }

  bool _roundBottomCorners;
  set roundBottomCorners(bool value) {
    if (_roundBottomCorners == value) return;
    _roundBottomCorners = value;
    markNeedsPaint();
  }

  final _clipLayer = LayerHandle<ClipRRectLayer>();
  final _transformLayer = LayerHandle<TransformLayer>();

  void _clearLayers() {
    _clipLayer.layer = null;
    _transformLayer.layer = null;
  }

  @override
  bool get alwaysNeedsCompositing => _progress > 0.001 && _progress < 0.999;

  @override
  void dispose() {
    _clearLayers();
    super.dispose();
  }

  @override
  void paint(PaintingContext context, Offset offset) {
    if (child == null) return;
    final p = _progress.clamp(0.0, 1.0);
    if (p >= 0.999) {
      _clearLayers();
      super.paint(context, offset);
      return;
    }
    if (p <= 0.001) {
      _clearLayers();
      return;
    }

    final targetGlobal = localToGlobal(Offset.zero) & size;
    final targetRect = Rect.fromLTWH(
      0,
      _dragOffset * p,
      size.width,
      size.height,
    );
    final anchorRectLocal =
        _anchorRect?.shift(-targetGlobal.topLeft) ??
        Rect.fromCenter(
          center: Offset(size.width / 2, size.height),
          width: 44,
          height: 44,
        );

    final morphed = Rect.lerp(anchorRectLocal, targetRect, p)!;
    final startRadius = anchorRectLocal.shortestSide * 0.5;
    final topRadius = ui.lerpDouble(startRadius, _targetRadius, p)!;
    final bottomRadius = ui.lerpDouble(
      startRadius,
      _roundBottomCorners ? _targetRadius : 0.0,
      p,
    )!;
    final clipRRect = RRect.fromRectAndCorners(
      morphed,
      topLeft: Radius.circular(topRadius),
      topRight: Radius.circular(topRadius),
      bottomLeft: Radius.circular(bottomRadius),
      bottomRight: Radius.circular(bottomRadius),
    );

    final surfaceAlpha = (p / 0.16).clamp(0.0, 1.0);
    final revealProgress = ((p - 0.14) / 0.56).clamp(0.0, 1.0);

    // 1. Cheap GPU backdrop quad behind content
    context.canvas.drawRRect(
      clipRRect.shift(offset),
      Paint()..color = _surfaceColor.withValues(alpha: surfaceAlpha),
    );

    // 2. Clipped + uniformly transformed cached RepaintBoundary (no OpacityLayer!)
    if (revealProgress > 0.005) {
      final scaleX = math.max(0.2, morphed.width / math.max(1.0, size.width));
      final scaleY = math.max(0.2, morphed.height / math.max(1.0, size.height));
      final uniformScale = ui.lerpDouble(
        math.min(scaleX, scaleY).clamp(0.55, 1.0),
        1.0,
        p,
      )!;
      final cx = size.width * 0.5;
      final cy = size.height * 0.5;
      final tx = morphed.center.dx - cx;
      final ty = morphed.center.dy - cy;
      final matrix = Matrix4.identity()
        ..translateByDouble(cx + tx, cy + ty, 0, 1)
        ..scaleByDouble(uniformScale, uniformScale, 1, 1)
        ..translateByDouble(-cx, -cy, 0, 1);

      _clipLayer
          .layer = context.pushClipRRect(true, offset, morphed, clipRRect, (
        clipContext,
        clipOffset,
      ) {
        _transformLayer.layer = clipContext.pushTransform(
          true,
          clipOffset,
          matrix,
          (transformContext, transformOffset) =>
              super.paint(transformContext, transformOffset),
          oldLayer: _transformLayer.layer,
        );
        // 3. Fast veil quad fading out (1 -> 0) replaces expensive saveLayer OpacityLayer!
        if (revealProgress < 0.995) {
          clipContext.canvas.drawRRect(
            clipRRect.shift(clipOffset),
            Paint()
              ..color = _surfaceColor.withValues(alpha: 1.0 - revealProgress),
          );
        }
      }, oldLayer: _clipLayer.layer);
    } else {
      _clearLayers();
    }

    // 4. Fine luminous rim transitioning smoothly from button highlight to sheet border
    final rimColor = Color.lerp(_highlightColor, _borderColor, p)!;
    context.canvas.drawRRect(
      clipRRect.shift(offset).deflate(0.6),
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.15
        ..color = rimColor.withValues(alpha: surfaceAlpha),
    );
  }
}
