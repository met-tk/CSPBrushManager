// Encode the launcher's existing vector mark at the sizes used by Explorer.
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;

internal class AppIcon
{
    private static byte[] Render(int size)
    {
        using (var stream = new MemoryStream())
        using (var bmp = new Bitmap(size, size))
        {
            using (var g = Graphics.FromImage(bmp))
            {
                g.SmoothingMode = SmoothingMode.AntiAlias;
                g.Clear(Color.Transparent);
                g.ScaleTransform(size / 32f, size / 32f);
                using (GraphicsPath bg = new GraphicsPath())
                {
                    int r = 7;
                    bg.AddArc(1, 1, r * 2, r * 2, 180, 90);
                    bg.AddArc(31 - r * 2, 1, r * 2, r * 2, 270, 90);
                    bg.AddArc(31 - r * 2, 31 - r * 2, r * 2, r * 2, 0, 90);
                    bg.AddArc(1, 31 - r * 2, r * 2, r * 2, 90, 90);
                    bg.CloseFigure();
                    using (SolidBrush fill = new SolidBrush(Color.FromArgb(43, 45, 50))) g.FillPath(fill, bg);
                    using (Pen rim = new Pen(Color.FromArgb(88, 94, 108), 1f)) g.DrawPath(rim, bg);
                }
                using (Pen pen = new Pen(Color.FromArgb(183, 213, 255), 2.4f))
                {
                    pen.StartCap = LineCap.Round;
                    pen.EndCap = LineCap.Round;
                    g.DrawLine(pen, 13f, 18f, 24f, 7f);
                    g.DrawLine(pen, 16f, 21f, 25.5f, 10.5f);
                }
                using (SolidBrush tip = new SolidBrush(Color.FromArgb(136, 213, 186)))
                {
                    g.FillEllipse(tip, 6.5f, 17.5f, 9f, 7.5f);
                }
            }
            bmp.Save(stream, ImageFormat.Png);
            return stream.ToArray();
        }
    }

    private static void Main(string[] args)
    {
        int[] sizes = { 16, 24, 32, 48, 64, 128, 256 };
        var images = Array.ConvertAll(sizes, Render);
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
