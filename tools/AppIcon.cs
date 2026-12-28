// Render the same mark as the WebView. Only the build helper needs WPF.
using System;
using System.Globalization;
using System.IO;
using System.Collections.Generic;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Xml.Linq;

internal class AppIcon
{
    private static double Number(XElement element, string name)
    {
        return double.Parse((string)element.Attribute(name), CultureInfo.InvariantCulture);
    }

    private static Color ColorOf(string value)
    {
        return (Color)ColorConverter.ConvertFromString(value);
    }

    // The project mark uses absolute linear gradients and filled SVG paths.
    private static DrawingGroup ReadMark(string path)
    {
        XElement svg = XElement.Load(path);
        XNamespace ns = "http://www.w3.org/2000/svg";
        if ((string)svg.Attribute("viewBox") != "0 0 128 128")
            throw new InvalidDataException("Expected a 128-unit square mark.");
        var fills = new Dictionary<string, Brush>();
        foreach (var gradient in svg.Descendants(ns + "linearGradient"))
        {
            if ((string)gradient.Attribute("gradientUnits") != "userSpaceOnUse")
                throw new InvalidDataException("Expected absolute gradient coordinates.");
            var brush = new LinearGradientBrush {
                MappingMode = BrushMappingMode.Absolute,
                StartPoint = new Point(Number(gradient, "x1"), Number(gradient, "y1")),
                EndPoint = new Point(Number(gradient, "x2"), Number(gradient, "y2"))
            };
            foreach (var stop in gradient.Elements(ns + "stop"))
                brush.GradientStops.Add(new GradientStop(ColorOf((string)stop.Attribute("stop-color")), Number(stop, "offset")));
            fills.Add("url(#" + (string)gradient.Attribute("id") + ")", brush);
        }
        var mark = new DrawingGroup();
        using (var context = mark.Open())
        {
            foreach (var part in svg.Elements())
            {
                if (part.Name == ns + "defs") continue;
                if (part.Name != ns + "path" || part.Attribute("transform") != null || part.Attribute("stroke") != null)
                    throw new InvalidDataException("Use filled paths without transforms in mark.svg.");
                string fill = (string)part.Attribute("fill");
                Brush brush;
                if (!fills.TryGetValue(fill, out brush)) brush = new SolidColorBrush(ColorOf(fill));
                context.DrawGeometry(brush, null, Geometry.Parse((string)part.Attribute("d")));
            }
        }
        mark.Freeze();
        return mark;
    }

    private static byte[] Render(DrawingGroup mark, int size)
    {
        var visual = new DrawingVisual();
        using (var context = visual.RenderOpen())
        {
            context.PushTransform(new ScaleTransform(size / 128.0, size / 128.0));
            context.DrawDrawing(mark);
            context.Pop();
        }
        var bitmap = new RenderTargetBitmap(size, size, 96, 96, PixelFormats.Pbgra32);
        bitmap.Render(visual);
        var encoder = new PngBitmapEncoder();
        encoder.Frames.Add(BitmapFrame.Create(bitmap));
        using (var stream = new MemoryStream())
        {
            encoder.Save(stream);
            return stream.ToArray();
        }
    }

    [STAThread]
    private static void Main(string[] args)
    {
        var mark = ReadMark(args[1]);
        int[] sizes = { 16, 20, 24, 32, 40, 48, 64, 96, 128, 256 };
        var images = Array.ConvertAll(sizes, size => Render(mark, size));
        using (var output = new BinaryWriter(new FileStream(args[0], FileMode.CreateNew)))
        {
            output.Write((short)0);
            output.Write((short)1);
            output.Write((short)sizes.Length);
            int offset = 6 + 16 * sizes.Length;
            for (int i = 0; i < sizes.Length; i++)
            {
                output.Write((byte)(sizes[i] % 256));
                output.Write((byte)(sizes[i] % 256));
                output.Write((short)0);
                output.Write((short)1);
                output.Write((short)32);
                output.Write(images[i].Length);
                output.Write(offset);
                offset += images[i].Length;
            }
            foreach (var bytes in images) output.Write(bytes);
        }
    }
}
